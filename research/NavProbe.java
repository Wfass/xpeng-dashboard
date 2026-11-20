// NavProbe: queue an arbitrary 0x21701601 (navigation ICM message) payload through
// the same xp_shared_memory path the lyrics worker uses.
//
// Modes:
//   bad              malformed JSON, raw                  -> "Fail to parse navi cjson" if delivered
//   bad-prefix       malformed JSON, 4-byte length prefix -> distinguishes prefix handling
//   min              only nextRouteName + segmentRemainDistDisplay (warnings on the meter)
//   full             the complete flat field set (no missing-field warnings)
//   raw:<json>       arbitrary payload (no prefix)
//
// A successful send only means the binder call returned. Delivery is proven on the
// meter side (IcmCardDeploy log-grep).
import android.os.*;
import java.lang.reflect.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public class NavProbe {
  static Object call(Object o, String n, Class<?>[] t, Object... a) throws Exception {
    Method m = o.getClass().getMethod(n, t);
    m.setAccessible(true);
    return m.invoke(o, a);
  }

  static String full() {
    return "{\"enable\":\"1\",\"msgType\":7,\"navi\":{"
        + "\"curRouteName\":\"探路者大道\",\"nextRouteName\":\"测试路口\","
        + "\"isShowExitInfo\":0,\"exitInfo\":\"\","
        + "\"segmentRemainDist\":120,\"segmentRemainDistDisplay\":\"120m\","
        + "\"segmentRemainDistUnitDisplay\":0,\"segmentRemainProgress\":50,"
        + "\"routeRemainDist\":1200.0,\"routeRemainDistDisplay\":\"1.2km\","
        + "\"routeRemainDistUnitDisplay\":0,\"routeRemainTime\":180.0,"
        + "\"isTightTurnShow\":0,"
        + "\"nextManeuverID\":7,\"nextManeuverDist\":120,"
        + "\"nextManeuverDistDisplay\":\"120m\",\"nextManeuverDistUnitDisplay\":0"
        + "},\"maneuver\":{\"maneuverID\":7,\"maneuverData\":\"\"},"
        + "\"lane\":{\"isLaneShow\":0,\"laneType\":0},"
        + "\"locInfo\":{\"carDir\":0},"
        + "\"camera\":{\"isShowCamera\":0,\"isCameraShow\":0,\"isIntervalCameraShow\":0}}";
  }

  public static void main(String[] args) throws Exception {
    Looper.prepareMainLooper();
    String mode = args.length > 0 ? args[0] : "bad";
    boolean prefix = mode.endsWith("-prefix");
    if (prefix) mode = mode.substring(0, mode.length() - 7);
    String json;
    if (mode.equals("bad")) json = "{bad";
    else if (mode.equals("min"))
      json = "{\"navi\":{\"nextRouteName\":\"测试路口\",\"segmentRemainDistDisplay\":\"120m\"}}";
    else if (mode.equals("full")) json = full();
    else if (mode.startsWith("raw:")) json = mode.substring(4);
    else json = mode;

    byte[] raw = json.getBytes(StandardCharsets.UTF_8);
    byte[] payload = raw;
    if (prefix) {
      payload = ByteBuffer.allocate(4 + raw.length).order(ByteOrder.LITTLE_ENDIAN)
          .putInt(raw.length).put(raw).array();
    }

    IBinder binder = (IBinder) Class.forName("android.os.ServiceManager")
        .getMethod("getService", String.class).invoke(null, "car_service");
    Object car = Class.forName("android.car.ICar$Stub")
        .getMethod("asInterface", IBinder.class).invoke(null, binder);
    Object shm = Class.forName("android.car.xpsharedmemory.IXpSharedMemory$Stub")
        .getMethod("asInterface", IBinder.class).invoke(null,
            call(car, "getCarService", new Class[]{String.class}, "xp_shared_memory"));

    Method fromData = ParcelFileDescriptor.class.getDeclaredMethod("fromData", byte[].class, String.class);
    fromData.setAccessible(true);
    long t0 = System.currentTimeMillis();
    try (ParcelFileDescriptor fd =
             (ParcelFileDescriptor) fromData.invoke(null, payload, "nav-probe")) {
      call(shm, "queueMemoryBuffer", new Class[]{int.class, ParcelFileDescriptor.class, int.class},
          0x21701601, fd, payload.length);
    }
    System.out.println("NAV_PROBE_SENT t=" + t0 + " mode=" + mode + " prefix=" + prefix
        + " bytes=" + payload.length);
  }
}
