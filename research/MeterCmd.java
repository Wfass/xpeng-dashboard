// Minimal meter shell RPC runner: pass one shell command as argv[1].
// LyricsSet's transport without the lyric payload — the full IcmCardDeploy jar
// gets OOM-Killed on the CDU under memory pressure, this one stays small.
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

public class MeterCmd {
  static final String HOST = "172.20.1.40", SRC = "172.20.1.45";
  static final int PORT = 30510;
  static int session = (int) (System.currentTimeMillis() & 0xffff);
  public static void main(String[] args) throws Exception {
    String out = rpc(args[0]);
    System.out.println(out.trim().replaceAll("[^ -~\n]", "?"));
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
      socket.setSoTimeout(15000);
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
