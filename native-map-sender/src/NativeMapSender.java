import android.os.IBinder;
import android.os.ParcelFileDescriptor;
import android.graphics.BitmapFactory;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.lang.reflect.Method;

/**
 * Transport prototype for the factory navigation-image channel.
 *
 * The renderer is deliberately separate: this class accepts a JPEG frame,
 * reads the instrument's current request, and can submit the frame through
 * the same shared-memory route used by CarIcmManager.setIcmNavigationBmp().
 */
public final class NativeMapSender {
  private static final int NAV_IMAGE_CHANNEL = 0x2170161d;
  private static final int MAX_JPEG_BYTES = 5 * 1024 * 1024;
  private static final float MAX_PARKED_SPEED_KMH = 0.1f;
  private static final int PARK_GEAR = 4;
  private NativeMapSender() {}

  public static void main(String[] args) throws Exception {
    if (args.length < 2 || args.length > 3 ||
        !("--inspect".equals(args[0]) || "--send".equals(args[0]))) {
      usage();
      System.exit(2);
      return;
    }

    boolean send = "--send".equals(args[0]);
    boolean allowSizeMismatch = args.length == 3 && "--allow-size-mismatch".equals(args[2]);
    if (args.length == 3 && !allowSizeMismatch) {
      usage();
      System.exit(2);
      return;
    }

    File jpegFile = new File(args[1]);
    byte[] jpeg = readBounded(jpegFile, MAX_JPEG_BYTES);
    BitmapFactory.Options bounds = new BitmapFactory.Options();
    bounds.inJustDecodeBounds = true;
    BitmapFactory.decodeByteArray(jpeg, 0, jpeg.length, bounds);
    if (!"image/jpeg".equals(bounds.outMimeType) || bounds.outWidth <= 0 || bounds.outHeight <= 0) {
      throw new IllegalArgumentException("Input must be a decodable JPEG");
    }

    Object vehicle = service("android.car.hardware.XpVehicle.IXpVehicle", carService("xp_vehicle"));
    JSONObject request = new JSONObject((String) call(vehicle, "getNaviBmpInfoRequiredByIcm"));
    boolean needed = request.optBoolean("Need", false);
    int requestWidth = request.optInt("Size-w", 0);
    int requestHeight = request.optInt("Size-h", 0);
    int requestFps = request.optInt("Fps", 0);
    int format = request.optInt("Format", -1);
    boolean dimensionsMatch = bounds.outWidth == requestWidth && bounds.outHeight == requestHeight;

    System.out.println("ICM_REQUEST need=" + needed + " size=" + requestWidth + "x" + requestHeight +
        " fps=" + requestFps + " format=" + format);
    System.out.println("FRAME size=" + bounds.outWidth + "x" + bounds.outHeight + " bytes=" + jpeg.length +
        " dimensionsMatch=" + dimensionsMatch);

    if (!send) {
      System.out.println("DRY_RUN no image submitted");
      return;
    }
    if (!needed) throw new IllegalStateException("Instrument is not requesting a navigation image");
    if (!dimensionsMatch && !allowSizeMismatch) {
      throw new IllegalArgumentException("Frame dimensions differ from ICM request; explicit override required");
    }
    assertParked(vehicle);

    Object sharedMemory = service("android.car.xpsharedmemory.IXpSharedMemory", carService("xp_shared_memory"));
    Method fromData = ParcelFileDescriptor.class.getDeclaredMethod("fromData", byte[].class, String.class);
    fromData.setAccessible(true);
    try (ParcelFileDescriptor pfd = (ParcelFileDescriptor) fromData.invoke(null, jpeg, "native-map-sender")) {
      call(sharedMemory, "queueMemoryBuffer",
          new Class<?>[] {int.class, ParcelFileDescriptor.class, int.class},
          NAV_IMAGE_CHANNEL, pfd, jpeg.length);
    }
    System.out.println("SUBMITTED channel=0x2170161d bytes=" + jpeg.length +
        " size=" + bounds.outWidth + "x" + bounds.outHeight);
  }

  private static void assertParked(Object vehicle) throws Exception {
    float speed = ((Number) call(vehicle, "getVcuRawCarSpeed")).floatValue();
    int gear = ((Number) call(vehicle, "getVcuRealGearLevel")).intValue();
    System.out.println("VEHICLE speed=" + speed + " gear=" + gear);
    if (Float.isNaN(speed) || Math.abs(speed) > MAX_PARKED_SPEED_KMH || gear != PARK_GEAR) {
      throw new IllegalStateException("Image submission blocked: vehicle must be stationary in P (gear 4)");
    }
  }

  private static byte[] readBounded(File file, int maxBytes) throws Exception {
    if (!file.isFile() || file.length() <= 0 || file.length() > maxBytes) {
      throw new IllegalArgumentException("JPEG must be a non-empty file no larger than 5 MiB");
    }
    try (FileInputStream in = new FileInputStream(file);
         ByteArrayOutputStream out = new ByteArrayOutputStream((int) file.length())) {
      byte[] buffer = new byte[32 * 1024];
      int count;
      while ((count = in.read(buffer)) != -1) {
        if (out.size() + count > maxBytes) throw new IllegalArgumentException("JPEG exceeds 5 MiB");
        out.write(buffer, 0, count);
      }
      return out.toByteArray();
    }
  }

  private static IBinder carService(String name) throws Exception {
    Class<?> manager = Class.forName("android.os.ServiceManager");
    IBinder binder = (IBinder) manager.getMethod("getService", String.class).invoke(null, "car_service");
    Object car = service("android.car.ICar", binder);
    return (IBinder) call(car, "getCarService", new Class<?>[] {String.class}, name);
  }

  private static Object service(String iface, IBinder binder) throws Exception {
    if (binder == null) throw new IllegalStateException("Car service unavailable: " + iface);
    return Class.forName(iface + "$Stub").getMethod("asInterface", IBinder.class).invoke(null, binder);
  }

  private static Object call(Object target, String name) throws Exception {
    return call(target, name, new Class<?>[0]);
  }

  private static Object call(Object target, String name, Class<?>[] types, Object... args) throws Exception {
    Method method = target.getClass().getMethod(name, types);
    method.setAccessible(true);
    return method.invoke(target, args);
  }

  private static void usage() {
    System.err.println("Usage: NativeMapSender --inspect <frame.jpg>");
    System.err.println("       NativeMapSender --send <frame.jpg> [--allow-size-mismatch]");
  }
}
