// Shell-side track skip via the music app's MediaSession transport controls.
// Usage: MediaSkip <count> <delaySec> [prev|next]
// Prints the track title before each skip so the log shows real track changes.
import android.content.Context;
import android.media.MediaMetadata;
import android.media.session.*;
import android.os.*;
import java.lang.reflect.*;

public class MediaSkip {
  public static void main(String[] args) throws Exception {
    int count = args.length > 0 ? Integer.parseInt(args[0]) : 5;
    long delay = (args.length > 1 ? Long.parseLong(args[1]) : 8) * 1000L;
    boolean prev = args.length > 2 && args[2].equals("prev");
    Looper.prepareMainLooper();
    Object thread = Class.forName("android.app.ActivityThread").getMethod("systemMain").invoke(null);
    Context ctx = (Context) call(thread, "getSystemContext", new Class[]{});
    MediaSessionManager mgr = (MediaSessionManager) ctx.getSystemService("media_session");
    MediaController mc = null;
    for (MediaController c : mgr.getActiveSessions(null))
      if (c.getPackageName().equals("com.xiaopeng.musicradio")) { mc = c; break; }
    if (mc == null) { System.out.println("NO_SESSION"); System.exit(1); }
    for (int i = 0; i < count; i++) {
      MediaMetadata md = mc.getMetadata();
      String t = md == null ? "?" : md.getString(MediaMetadata.METADATA_KEY_TITLE);
      System.out.println("SKIP " + (i + 1) + "/" + count + " FROM=" + t);
      System.out.flush();
      if (prev) mc.getTransportControls().skipToPrevious();
      else mc.getTransportControls().skipToNext();
      Thread.sleep(delay);
    }
    MediaMetadata md = mc.getMetadata();
    System.out.println("FINAL=" + (md == null ? "?" : md.getString(MediaMetadata.METADATA_KEY_TITLE)));
    System.exit(0);
  }
  static Object call(Object t, String m, Class[] sig, Object... a) throws Exception {
    Method method = t.getClass().getMethod(m, sig); method.setAccessible(true); return method.invoke(t, a);
  }
}
