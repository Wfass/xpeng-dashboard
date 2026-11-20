// Push four lyric rows (args[0..3], or default A/B/C/D labels) to /tmp/lyrics-live.txt.
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class LyricsSet {
  static final String HOST = "172.20.1.40", SRC = "172.20.1.45";
  static final int PORT = 30510;
  static int session = (int) (System.currentTimeMillis() & 0xffff);
  public static void main(String[] args) throws Exception {
    String r1 = args.length > 0 ? args[0] : "R1-alpha";
    String r2 = args.length > 1 ? args[1] : "R2-beta";
    String r3 = args.length > 2 ? args[2] : "R3-gamma";
    String r4 = args.length > 3 ? args[3] : "R4-delta";
    String text = r1 + "\u001e" + r2 + "\u001e" + r3 + "\u001e" + r4;
    String b64 = Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    String out = rpc("printf '%s' '" + b64 + "' | base64 -d > /tmp/lyrics-live.txt.tmp && mv /tmp/lyrics-live.txt.tmp /tmp/lyrics-live.txt && echo PUSH_OK");
    System.out.println("RPC_OUT=" + out.trim().replaceAll("[^ -~]", "?"));
  }
  static String rpc(String command) throws Exception {
    int id = (++session) & 0xffff;
    ByteArrayOutputStream payload = new ByteArrayOutputStream(), header = new ByteArrayOutputStream();
    header.write(8); varint(header, 0x7e710000L + id); field(payload, 1, header.toByteArray());
    field(payload, 2, "shell".getBytes(StandardCharsets.UTF_8));
    field(payload, 2, command.getBytes(StandardCharsets.UTF_8));
    try (Socket socket = new Socket()) {
      socket.bind(new InetSocketAddress(SRC, 0));
      socket.connect(new InetSocketAddress(HOST, PORT), 1500);
      socket.setSoTimeout(3000);
      DataOutputStream out = new DataOutputStream(socket.getOutputStream());
      out.writeShort(0x101); out.writeShort(0x211); out.writeInt(8 + payload.size());
      out.writeShort(0x7e71); out.writeShort(id); out.write(new byte[]{1, 0, 0, 0});
      payload.writeTo(out); out.flush();
      DataInputStream in = new DataInputStream(socket.getInputStream());
      int service = in.readUnsignedShort(), method = in.readUnsignedShort(), size = in.readInt();
      int client = in.readUnsignedShort(), responseId = in.readUnsignedShort();
      in.readUnsignedByte(); in.readUnsignedByte(); in.readUnsignedByte(); in.readUnsignedByte();
      byte[] body = new byte[Math.max(0, size - 8)]; in.readFully(body);
      return new String(body, StandardCharsets.UTF_8);
    }
  }
  static void field(OutputStream out, int n, byte[] v) throws IOException { varint(out, n * 8L + 2); varint(out, v.length); out.write(v); }
  static void varint(OutputStream out, long v) throws IOException { while (v > 127) { out.write(((int) v & 127) | 128); v >>>= 7; } out.write((int) v); }
}
