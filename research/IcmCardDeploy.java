import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;

/** Narrow deployment helper for one backed-up Kanzi card resource. */
public final class IcmCardDeploy {
    private static final String DEVICE = "172.20.1.40";
    private static final String SOURCE = "172.20.1.45";
    private static final String ACTIVE = "/app/hmi/bin/card.kzb";
    private static final String ORIGINAL = "/data/icm-card-original.kzb";
    private static final String CANDIDATE = "/data/icm-card-candidate.kzb";
    private static final String CANDIDATE_V2 = "/data/icm-card-candidate-v2.kzb";
    private static final String CANDIDATE_V3 = "/data/icm-card-candidate-v3.kzb";
    private static final String CANDIDATE_V4 = "/data/icm-card-candidate-v4.kzb";
    private static final String CANDIDATE_V5 = "/data/icm-card-candidate-v5.kzb";
    private static final String CANDIDATE_V6 = "/data/icm-card-candidate-v6.kzb";
    private static final String CANDIDATE_V7 = "/data/icm-card-candidate-v7.kzb";
    private static final String CANDIDATE_V8 = "/data/icm-card-candidate-v8.kzb";
    private static final String CANDIDATE_V9 = "/data/icm-card-candidate-v9.kzb";
    private static final String CANDIDATE_V10 = "/data/icm-card-candidate-v10.kzb";
    private static final String CANDIDATE_V11 = "/data/icm-card-candidate-v11.kzb";
    private static final String CANDIDATE_V12 = "/data/icm-card-candidate-v12.kzb";
    private static final String CANDIDATE_V13 = "/data/icm-card-candidate-v13.kzb";
    private static final String CANDIDATE_V14 = "/data/icm-card-candidate-v14.kzb";
    private static final String CANDIDATE_V15 = "/data/icm-card-candidate-v15.kzb";
    private static final String CANDIDATE_V16 = "/data/icm-card-candidate-v16.kzb";
    private static final String CANDIDATE_V17 = "/data/icm-card-candidate-v17.kzb";
    private static final String CANDIDATE_V18 = "/data/icm-card-candidate-v18.kzb";
    private static final String CANDIDATE_V19 = "/data/icm-card-candidate-v19.kzb";
    private static final String CANDIDATE_V21 = "/data/icm-card-candidate-v21.kzb";
    private static final String CANDIDATE_V22 = "/data/icm-card-candidate-v22.kzb";
    private static final String CANDIDATE_V23 = "/data/icm-card-candidate-v23.kzb";
    private static final String INJECT = "/data/liblyrics_inject.so";
    private static final String INJECT_T = "/data/liblyrics_inject-t.so";
    private static final String LOCAL_INJECT = "/data/local/tmp/liblyrics_inject.so";
    private static final String LOCAL_INJECT_T = "/data/local/tmp/liblyrics_inject-t.so";
    private static final String WRAPPER_B64 = "IyEvYmluL3NoCkxEX1BSRUxPQUQ9L2RhdGEvbGlibHlyaWNzX2luamVjdC5zbyBleGVjIC9hcHAvaG1pL2Jpbi9FQ2x1c3Rlci5yZWFsICIkQCIK";
    private static final String LOCAL_ORIGINAL = "/data/local/tmp/icm-card-original.kzb";
    private static final String LOCAL_CANDIDATE = "/data/local/tmp/icm-card-candidate.kzb";
    private static final String LOCAL_CANDIDATE_V2 = "/data/local/tmp/icm-card-candidate-v2.kzb";
    private static final String LOCAL_CANDIDATE_V3 = "/data/local/tmp/icm-card-candidate-v3.kzb";
    private static final String LOCAL_CANDIDATE_V4 = "/data/local/tmp/icm-card-candidate-v4.kzb";
    private static final String LOCAL_CANDIDATE_V5 = "/data/local/tmp/icm-card-candidate-v5.kzb";
    private static final String LOCAL_CANDIDATE_V6 = "/data/local/tmp/icm-card-candidate-v6.kzb";
    private static final String LOCAL_CANDIDATE_V7 = "/data/local/tmp/icm-card-candidate-v7.kzb";
    private static final String LOCAL_CANDIDATE_V8 = "/data/local/tmp/icm-card-candidate-v8.kzb";
    private static final String LOCAL_CANDIDATE_V9 = "/data/local/tmp/icm-card-candidate-v9.kzb";
    private static final String LOCAL_CANDIDATE_V10 = "/data/local/tmp/icm-card-candidate-v10.kzb";
    private static final String LOCAL_CANDIDATE_V11 = "/data/local/tmp/icm-card-candidate-v11.kzb";
    private static final String LOCAL_CANDIDATE_V12 = "/data/local/tmp/icm-card-candidate-v12.kzb";
    private static final String LOCAL_CANDIDATE_V13 = "/data/local/tmp/icm-card-candidate-v13.kzb";
    private static final String LOCAL_CANDIDATE_V14 = "/data/local/tmp/icm-card-candidate-v14.kzb";
    private static final String LOCAL_CANDIDATE_V15 = "/data/local/tmp/icm-card-candidate-v15.kzb";
    private static final String LOCAL_CANDIDATE_V16 = "/data/local/tmp/icm-card-candidate-v16.kzb";
    private static final String LOCAL_CANDIDATE_V17 = "/data/local/tmp/icm-card-candidate-v17.kzb";
    private static final String LOCAL_CANDIDATE_V18 = "/data/local/tmp/icm-card-candidate-v18.kzb";
    private static final String LOCAL_CANDIDATE_V19 = "/data/local/tmp/icm-card-candidate-v19.kzb";
    private static final String LOCAL_CANDIDATE_V21 = "/data/local/tmp/icm-card-candidate-v21.kzb";
    private static final String LOCAL_CANDIDATE_V22 = "/data/local/tmp/icm-card-candidate-v22.kzb";
    private static final String LOCAL_CANDIDATE_V23 = "/data/local/tmp/icm-card-candidate-v23.kzb";
    private static final String AGENT = "/data/icm-agent/icm-agent";
    private static final String LOCAL_AGENT = "/data/local/tmp/icm-agent";
    private static final String AGENT_DIR = "/data/icm-agent";
    private static final String AGENT_HOST = "172.20.1.45";
    private static final int AGENT_PORT = 48730;
    private static final int BLOCK = 24576;
    private static final int WRITE_CHUNK = 7000;
    private static int session = (int) (System.currentTimeMillis() & 0xffff);

    public static void main(String[] args) throws Exception {
        if (args.length < 1) throw new IllegalArgumentException("operation required");
        switch (args[0]) {
            case "stage-original": stage(LOCAL_ORIGINAL, ORIGINAL); return;
            case "stage-candidate": stage(LOCAL_CANDIDATE, CANDIDATE); return;
            case "stage-candidate-v2": stage(LOCAL_CANDIDATE_V2, CANDIDATE_V2); return;
            case "stage-candidate-v3": stage(LOCAL_CANDIDATE_V3, CANDIDATE_V3); return;
            case "stage-candidate-v4": stage(LOCAL_CANDIDATE_V4, CANDIDATE_V4); return;
            case "stage-candidate-v5": stage(LOCAL_CANDIDATE_V5, CANDIDATE_V5); return;
            case "stage-candidate-v6": stage(LOCAL_CANDIDATE_V6, CANDIDATE_V6); return;
            case "stage-candidate-v7": stage(LOCAL_CANDIDATE_V7, CANDIDATE_V7); return;
            case "stage-candidate-v8": stage(LOCAL_CANDIDATE_V8, CANDIDATE_V8); return;
            case "stage-candidate-v9": stage(LOCAL_CANDIDATE_V9, CANDIDATE_V9); return;
            case "stage-candidate-v10": stage(LOCAL_CANDIDATE_V10, CANDIDATE_V10); return;
            case "stage-candidate-v11": stage(LOCAL_CANDIDATE_V11, CANDIDATE_V11); return;
            case "stage-candidate-v12": stage(LOCAL_CANDIDATE_V12, CANDIDATE_V12); return;
            case "stage-candidate-v13": stage(LOCAL_CANDIDATE_V13, CANDIDATE_V13); return;
            case "stage-candidate-v14": stage(LOCAL_CANDIDATE_V14, CANDIDATE_V14); return;
            case "stage-candidate-v15": stage(LOCAL_CANDIDATE_V15, CANDIDATE_V15); return;
            case "stage-candidate-v16": stage(LOCAL_CANDIDATE_V16, CANDIDATE_V16); return;
            case "stage-candidate-v17": stage(LOCAL_CANDIDATE_V17, CANDIDATE_V17); return;
            case "stage-candidate-v18": stage(LOCAL_CANDIDATE_V18, CANDIDATE_V18); return;
            case "stage-candidate-v19": stage(LOCAL_CANDIDATE_V19, CANDIDATE_V19); return;
            case "stage-candidate-v21": stage(LOCAL_CANDIDATE_V21, CANDIDATE_V21); return;
            case "stage-candidate-v22": stage(LOCAL_CANDIDATE_V22, CANDIDATE_V22); return;
            case "stage-candidate-v23": stage(LOCAL_CANDIDATE_V23, CANDIDATE_V23); return;
            case "stage-debug": System.out.print(rpc("df -h /data /tmp 2>&1; echo ---FILES; ls -l /data/icm-card-candidate-v19.kzb* 2>&1; echo ---DMESG; dmesg 2>/dev/null | tail -15")); return;
            case "lyrics-file": System.out.print(rpc("ls -l /tmp/lyrics-live.txt 2>&1; echo ---OD; od -An -c /tmp/lyrics-live.txt 2>/dev/null | head -8")); return;
            case "stage-inject": stage(LOCAL_INJECT, INJECT); return;
            case "stage-inject-t": stage(LOCAL_INJECT_T, INJECT_T); return;
            case "install-wrapper": System.out.print(rpc("cp -p /app/hmi/bin/ECluster /app/hmi/bin/ECluster.real && printf '%s' '" + WRAPPER_B64 + "' | base64 -d > /app/hmi/bin/ECluster.new && chown 0:0 /app/hmi/bin/ECluster.new && chmod 755 /app/hmi/bin/ECluster.new && sync && mv -f /app/hmi/bin/ECluster.new /app/hmi/bin/ECluster && sync && echo WRAPPER_OK")); return;
            case "restore-wrapper": System.out.print(rpc("if [ -f /app/hmi/bin/ECluster.real ]; then cp -p /app/hmi/bin/ECluster.real /app/hmi/bin/ECluster && echo RESTORED; else echo NO_BACKUP; fi")); return;
            case "wrapper-status": System.out.print(rpc("ls -l /app/hmi/bin/ECluster /app/hmi/bin/ECluster.real; echo ---HEAD; head -3 /app/hmi/bin/ECluster; echo ---LOG; tail -10 /tmp/lyrics-inject.log 2>/dev/null")); return;
            case "rm-inject": System.out.print(rpc("rm -f " + INJECT + " " + INJECT + ".b64.part && echo RM_OK")); return;
            case "busybox-info": System.out.print(rpc("grep -a -o 'ld-linux.so[.0-9]*' /bin/busybox | head -2; echo ---ELF; head -c 20 /bin/busybox | od -An -tx1")); return;
            case "hook-test": System.out.print(rpc("ls -l /bin/ls /bin/date /bin/busybox 2>&1; readlink -f /bin/ls 2>&1; echo ---RUN; LD_PRELOAD=/data/liblyrics_inject.so /bin/ls / >/dev/null 2>&1; echo LS_RC=$?; LD_PRELOAD=/data/liblyrics_inject.so /bin/date 2>&1 | head -2; echo ---LOG; cat /tmp/lyrics-inject.log 2>/dev/null")); return;
            case "restart-ec": System.out.print(rpc("rm -f /tmp/lyrics-inject.log; kill -9 $(pidof ECluster.real) 2>/dev/null; sleep 5; echo PID=$(pidof ECluster.real); echo ---LOG; cat /tmp/lyrics-inject.log 2>/dev/null")); return;
            case "so-check": System.out.print(rpc("ls -l /data/liblyrics_inject.so; busybox sha256sum /data/liblyrics_inject.so; echo PID=$(pidof ECluster.real)")); return;
            case "so-status": System.out.print(rpc("ls -l /data/liblyrics_inject.so; busybox sha256sum /data/liblyrics_inject.so; echo ---LOG; rm -f /tmp/lyrics-inject.log; kill -9 $(pidof ECluster.real) 2>/dev/null; echo KILLED; sleep 3; ps -ef | grep '[E]Cluster'; echo ---NEWLOG; cat /tmp/lyrics-inject.log 2>/dev/null")); return;
            case "bind-test": System.out.print(rpc("LD_DEBUG=bindings LD_PRELOAD=/data/liblyrics_inject-t.so /bin/date 2>&1 | grep -E 'gettimeofday|clock_gettime|liblyrics' | head -12")); return;
            case "hook-test2": System.out.print(rpc("rm -f /tmp/lyrics-inject.log; LD_PRELOAD=/data/liblyrics_inject-t.so /bin/date 2>&1 | head -2; echo ---LOG; cat /tmp/lyrics-inject.log 2>/dev/null")); return;
            case "inject-full": System.out.print(rpc("cat /tmp/lyrics-inject.log 2>/dev/null; echo ---SO; ls -l /data/liblyrics_inject*; echo ---MAPSFULL; p=$(pidof ECluster.real || pidof ECluster); grep -a liblyrics /proc/$p/maps")); return;
            case "cardxml": System.out.print(rpc("ls -l /app/hmi/bin/xml/card.xml; echo ---XML; cat /app/hmi/bin/xml/card.xml 2>/dev/null | head -c 6000")); return;
            case "cardxml-music": System.out.print(rpc("grep -n -i -A30 'Music' /app/hmi/bin/xml/card.xml | head -80")); return;
            case "cardxml-add-lyrics": System.out.print(rpc("mount -o remount,rw / && cp -p /app/hmi/bin/xml/card.xml /data/card.xml.orig && sed 's|</Card>|    <Lyrics>\\n        <Row1 type=\"string\"></Row1>\\n        <Row2 type=\"string\"></Row2>\\n        <Row3 type=\"string\"></Row3>\\n        <Row4 type=\"string\"></Row4>\\n    </Lyrics>\\n</Card>|' /app/hmi/bin/xml/card.xml > /data/card.xml.new && grep -c Lyrics /data/card.xml.new && cp /data/card.xml.new /app/hmi/bin/xml/card.xml && sync && mount -o remount,ro /dev/mmcblk0p5 / && echo XML_OK")); return;
            case "cardxml-tail": System.out.print(rpc("tail -12 /app/hmi/bin/xml/card.xml; echo ---ORIG; ls -l /data/card.xml.orig 2>&1")); return;
            case "cardxml-restore": System.out.print(rpc("if [ -f /data/card.xml.orig ]; then cp -p /data/card.xml.orig /app/hmi/bin/xml/card.xml && sync && echo XML_RESTORED; else echo NO_BACKUP; fi")); return;
            case "dump-active": dump(ACTIVE); return;
            case "dump-original": dump(ORIGINAL); return;
            case "dump-candidate": dump(CANDIDATE); return;
            case "dump-candidate-v2": dump(CANDIDATE_V2); return;
            case "dump-candidate-v3": dump(CANDIDATE_V3); return;
            case "dump-candidate-v4": dump(CANDIDATE_V4); return;
            case "dump-candidate-v5": dump(CANDIDATE_V5); return;
            case "dump-candidate-v6": dump(CANDIDATE_V6); return;
            case "dump-candidate-v7": dump(CANDIDATE_V7); return;
            case "dump-candidate-v8": dump(CANDIDATE_V8); return;
            case "dump-candidate-v9": dump(CANDIDATE_V9); return;
            case "dump-candidate-v10": dump(CANDIDATE_V10); return;
            case "dump-candidate-v11": dump(CANDIDATE_V11); return;
            case "dump-candidate-v12": dump(CANDIDATE_V12); return;
            case "dump-candidate-v13": dump(CANDIDATE_V13); return;
            case "dump-candidate-v14": dump(CANDIDATE_V14); return;
            case "dump-candidate-v15": dump(CANDIDATE_V15); return;
            case "dump-candidate-v16": dump(CANDIDATE_V16); return;
            case "dump-candidate-v17": dump(CANDIDATE_V17); return;
            case "dump-candidate-v18": dump(CANDIDATE_V18); return;
            case "dump-candidate-v19": dump(CANDIDATE_V19); return;
            case "dump-candidate-v21": dump(CANDIDATE_V21); return;
            case "stage-agent": stage(LOCAL_AGENT, AGENT); return;
            case "agent-start": System.out.print(rpc("mkdir -p " + AGENT_DIR + " && chmod 755 " + AGENT + " && cd " + AGENT_DIR + " && (setsid ./icm-agent " + AGENT_HOST + " " + AGENT_PORT + " > agent.log 2>&1 < /dev/null & echo $! > agent.pid) ; sleep 2 ; cat agent.pid ; tail -2 agent.log 2>/dev/null")); return;
            case "agent-stop": System.out.print(rpc("p=$(cat " + AGENT_DIR + "/agent.pid 2>/dev/null); [ -n \"$p\" ] && kill $p; sleep 1; ps -ef | grep '[i]cm-agent' || echo AGENT_STOPPED")); return;
            case "agent-status": System.out.print(rpc("echo -n 'pid='; cat " + AGENT_DIR + "/agent.pid 2>/dev/null; ps -ef | grep '[i]cm-agent'; tail -3 " + AGENT_DIR + "/agent.log 2>/dev/null")); return;
            case "status": System.out.print(rpc("grep ' / ' /proc/mounts; ps -ef | grep '[E]Cluster'")); return;
            case "startup-sh": System.out.print(rpc("ls -la /root/app; echo ---HMI; ls -la /app/hmi | head -30; echo ---SCRIPTS; ls -la /root/app/*.sh /app/hmi/*.sh 2>/dev/null")); return;
            case "startup": System.out.print(rpc("p=$(pidof ECluster); echo PID=$p; tr '\\0' ' ' < /proc/$p/cmdline; echo; grep PPid /proc/$p/status; ls -l /proc/$p/exe; echo ---LIBS; ls -l /lib/libstdc++.so* /usr/lib/libstdc++.so* /lib/ld-linux.so.3 2>/dev/null; echo ---LAUNCH; grep -rIn 'ECluster' /etc/rc.d /app/hmi/bin/*.sh /app/hmi/*.sh 2>/dev/null | head -20")); return;
            case "cards": System.out.print(rpc("ls -l /data/icm-card-candidate-v*.kzb /data/icm-card-original.kzb 2>&1; echo ---ACTIVE; ls -l /app/hmi/bin/card.kzb; echo ---SHA; busybox sha256sum /app/hmi/bin/card.kzb 2>/dev/null || echo NO_SHA256SUM")); return;
            case "diagnose": System.out.print(rpc("fuser -vm / 2>&1; ls -l /app/hmi/bin/card.kzb*; grep -i -E 'remount|ext4' /data/Log/log0/kernel.txt | tail -20")); return;
            case "logs": System.out.print(rpc("grep -i -E 'KZB|Kanzi|card|exception|error|failed|crash' /data/Log/log0/main.txt | tail -60")); return;
            case "log-signals": System.out.print(rpc("grep -n -i -E 'UNHEALTHY|SIGSEGV|SIGABRT|segfault|abort|assert|fatal|backtrace|core dump|watchdog' /data/Log/log0/main.txt | tail -120")); return;
            case "log-kmsg": System.out.print(rpc("tail -150 /data/Log/log0/kernel.txt 2>/dev/null")); return;
            case "log-window": System.out.print(rpc("tail -120 /data/Log/log0/main.txt")); return;
            case "log-grep": System.out.print(rpc("tail -30000 /data/Log/log0/main.txt | grep -n -E '" + safePattern(args.length > 1 ? args[1] : "") + "' | tail -200")); return;
            case "log-count": System.out.print(rpc("wc -l /data/Log/log0/main.txt; tail -" + (args.length > 1 ? Integer.parseInt(args[1]) : 40) + " /data/Log/log0/main.txt")); return;
            case "agent-probe": agentProbe(); return;
            case "agent-probe2": System.out.print(rpc("for a in wget printf date awk free uptime; do busybox 2>/dev/null | tr ' ' '\\n' | grep -qx $a && printf '%s,' $a; done; echo; touch /data/.w && echo data-ok && rm -f /data/.w; touch /tmp/.w && echo tmp-ok && rm -f /tmp/.w")); return;
            case "devices": System.out.print(rpc("ls -l /dev/fb* /dev/graphics/* /dev/dri/* 2>&1; echo ---FDS; p=$(pidof ECluster); echo PID:$p; ls -l /proc/$p/fd 2>/dev/null | grep -E 'fb|dri|graphics|display|video|shm'; echo ---MAPS; grep -E 'fb|drm|mali|kgsl|display' /proc/$p/maps 2>/dev/null | head -20")); return;
            case "screencap": screencap("/dev/fb0"); return;
            case "writers": System.out.print(rpc("for p in /proc/[0-9]*; do for f in $p/fdinfo/*; do [ -r \"$f\" ] || continue; flags=$(awk '$1==\"flags:\" {print $2}' \"$f\"); case \"$flags\" in *1|*2|*3) fd=${f%/fdinfo/*}/fd/${f##*/}; target=$(readlink \"$fd\" 2>/dev/null); case \"$target\" in /app/*|/bin/*|/etc/*|/usr/*|/root/*|/lib/*) echo \"$p $fd $flags $target\";; esac;; esac; done; done")); return;
            case "remount-rw": System.out.print(rpc("mount -o remount,rw / && grep ' / ' /proc/mounts")); return;
            case "remount-ro": System.out.print(rpc("mount -o remount,ro /dev/mmcblk0p5 / 2>&1; echo MOUNT_RC:$?; grep ' / ' /proc/mounts")); return;
            case "remount-ro-n": System.out.print(rpc("mount -n -o remount,ro /dev/mmcblk0p5 / 2>&1; echo MOUNT_RC:$?; grep ' / ' /proc/mounts")); return;
            case "reboot": System.out.print(rpc("(sleep 2; sync; reboot) >/dev/null 2>&1 < /dev/null & echo REBOOT_QUEUED")); return;
            case "activate-candidate": System.out.print(rpc("cp " + CANDIDATE + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE")); return;
            case "activate-candidate-v2": System.out.print(rpc("cp " + CANDIDATE_V2 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V2")); return;
            case "activate-candidate-v3": System.out.print(rpc("cp " + CANDIDATE_V3 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V3")); return;
            case "activate-candidate-v4": System.out.print(rpc("cp " + CANDIDATE_V4 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V4")); return;
            case "activate-candidate-v5": System.out.print(rpc("cp " + CANDIDATE_V5 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V5")); return;
            case "activate-candidate-v6": System.out.print(rpc("cp " + CANDIDATE_V6 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V6")); return;
            case "activate-candidate-v7": System.out.print(rpc("cp " + CANDIDATE_V7 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V7")); return;
            case "activate-candidate-v8": System.out.print(rpc("cp " + CANDIDATE_V8 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V8")); return;
            case "activate-candidate-v9": System.out.print(rpc("cp " + CANDIDATE_V9 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V9")); return;
            case "activate-candidate-v10": System.out.print(rpc("cp " + CANDIDATE_V10 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V10")); return;
            case "activate-candidate-v11": System.out.print(rpc("cp " + CANDIDATE_V11 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V11")); return;
            case "activate-candidate-v12": System.out.print(rpc("cp " + CANDIDATE_V12 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V12")); return;
            case "activate-candidate-v13": System.out.print(rpc("cp " + CANDIDATE_V13 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V13")); return;
            case "activate-candidate-v14": System.out.print(rpc("cp " + CANDIDATE_V14 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V14")); return;
            case "activate-candidate-v15": System.out.print(rpc("cp " + CANDIDATE_V15 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V15")); return;
            case "activate-candidate-v16": System.out.print(rpc("cp " + CANDIDATE_V16 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V16")); return;
            case "activate-candidate-v17": System.out.print(rpc("cp " + CANDIDATE_V17 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V17")); return;
            case "activate-candidate-v18": System.out.print(rpc("cp " + CANDIDATE_V18 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V18")); return;
            case "activate-candidate-v19": System.out.print(rpc("cp " + CANDIDATE_V19 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V19")); return;
            case "activate-candidate-v21": System.out.print(rpc("cp " + CANDIDATE_V21 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V21")); return;
            case "activate-candidate-v22": System.out.print(rpc("cp " + CANDIDATE_V22 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V22")); return;
            case "activate-candidate-v23": System.out.print(rpc("cp " + CANDIDATE_V23 + " " + ACTIVE + ".new && chown 0:0 " + ACTIVE + ".new && chmod 644 " + ACTIVE + ".new && sync && mv -f " + ACTIVE + ".new " + ACTIVE + " && sync && echo ACTIVE_CANDIDATE_V23")); return;
            case "restore-original": System.out.print(rpc("cp " + ORIGINAL + " " + ACTIVE + ".restore && chown 0:0 " + ACTIVE + ".restore && chmod 644 " + ACTIVE + ".restore && sync && mv -f " + ACTIVE + ".restore " + ACTIVE + " && sync && echo ACTIVE_ORIGINAL")); return;
            default: throw new IllegalArgumentException("operation is not allowlisted");
        }
    }

    /** Restrict a grep pattern to a shell-safe alphabet (no quotes, '$', ';'). */
    private static String safePattern(String pattern) {
        if (!pattern.matches("[A-Za-z0-9 _.,:|=+()\\[\\]^*?/-]*")) throw new IllegalArgumentException("pattern not allowlisted");
        return pattern;
    }


    /** Read-only framebuffer capture: prints sysfs geometry, then the raw mmap
     *  bytes as base64 so the host can convert them to PNG. */
    private static void screencap(String device) throws Exception {
        String geo = rpc("for f in virtual_size stride bits_per_pixel modes rotate; do echo -n \"$f=\"; cat /sys/class/graphics/fb0/$f 2>/dev/null; echo; done");
        System.out.print("GEO_BEGIN\n" + geo + "GEO_END\n");
        System.out.flush();
        long size = 0;
        long stride = 0;
        long vy = 0;
        long bpp = 0;
        for (String line : geo.split("\n")) {
            if (line.startsWith("stride=")) stride = parseLongOrZero(line.substring(7).trim());
            if (line.startsWith("virtual_size=")) {
                String[] parts = line.substring(13).trim().split(",");
                if (parts.length == 2) vy = parseLongOrZero(parts[1].trim());
            }
            if (line.startsWith("bits_per_pixel=")) bpp = parseLongOrZero(line.substring(15).trim());
        }
        if (stride > 0 && vy > 0 && bpp > 0) size = stride * vy * (bpp / 8);
        if (size <= 0 || size > 16L * 1024 * 1024) {
            String probe = rpc("awk '/\\/dev\\/fb0/ {print $1}' /proc/$(pidof ECluster.real || pidof ECluster)/maps | head -1");
            if (!probe.trim().isEmpty()) {
                String[] range = probe.trim().split("-");
                if (range.length == 2) {
                    size = Long.parseLong(range[1], 16) - Long.parseLong(range[0], 16);
                }
            }
        }
        if (size <= 0 || size > 16L * 1024 * 1024) throw new IOException("framebuffer size unknown");
        System.out.println("SIZE=" + size);
        System.out.flush();
        // The meter-side shell RPC kills commands that run >5 s, so one big
        // dd|gzip pass fails. Page the raw fb through small chunked reads
        // (~100 ms each) instead; the host does the PNG work.
        int chunks = (int) ((size + BLOCK - 1) / BLOCK);
        for (int i = 0; i < chunks; i++) {
            String encoded = rpc("dd if=" + device + " bs=" + BLOCK + " skip=" + i + " count=1 2>/dev/null | base64");
            System.out.print(encoded.replaceAll("\\s+", ""));
            System.out.flush();
        }
        System.out.println("\nEND");
    }

    private static long parseLongOrZero(String value) {
        try { return Long.parseLong(value); } catch (NumberFormatException e) { return 0; }
    }

    /** Read-only probe used while designing the meter agent: shell/busybox
     *  capabilities and the route towards the head unit. */
    private static void agentProbe() throws Exception {
        System.out.print(rpc("echo -n 'NC='; busybox 2>/dev/null | tr ' ' '\\n' | grep -x nc || echo no-nc; "
                + "echo -n 'IP='; which ip || which ifconfig; "
                + "ip route 2>/dev/null | head -4; "
                + "echo -n 'CDU='; ping -c1 -W1 172.20.1.45 >/dev/null 2>&1 && echo reachable || echo no-ping; "
                + "echo -n 'ARCH='; uname -m; "
                + "echo -n 'DATA='; touch /data/local/tmp/.agent-probe && echo writable && rm -f /data/local/tmp/.agent-probe"));
    }

    private static void stage(String local, String remote) throws Exception {
        File file = new File(local);
        long size = file.length();
        if (!file.isFile() || size < 1024 || size > 8L * 1024 * 1024) throw new IOException("local input outside bounds");
        String part = remote + ".b64.part";
        String ready = rpc("if [ -e " + remote + " ] || [ -e " + part + " ]; then echo EXISTS; else : > " + part + " && echo READY; fi");
        if (!ready.contains("READY")) throw new IOException("remote destination already exists");
        // Stream the file in small slices: encoding a whole multi-MB file into
        // one String OOM-kills app_process on the meter (seen as "Killed").
        MessageDigest live = MessageDigest.getInstance("SHA-256");
        byte[] slice = new byte[4608];
        try (FileInputStream in = new FileInputStream(file)) {
            int n;
            while ((n = in.read(slice)) > 0) {
                live.update(slice, 0, n);
                String chunk = Base64Encoder.encode(Arrays.copyOf(slice, n));
                String result = rpc("printf '%s' '" + chunk + "' >> " + part + " && echo CHUNK_OK");
                if (!result.contains("CHUNK_OK")) throw new IOException("remote chunk write failed");
            }
        }
        String finish = rpc("base64 -d " + part + " > " + remote + ".part && test \"$(stat -c '%s' " + remote + ".part)\" = '" + size + "' && chmod 600 " + remote + ".part && mv " + remote + ".part " + remote + " && sync && rm -f " + part + " && echo STAGED_OK");
        if (!finish.contains("STAGED_OK")) throw new IOException("remote stage finalize failed");
        System.out.println("STAGED " + size + " bytes sha256=" + hex(live.digest()) + " path=" + remote);
    }

    private static void dump(String remote) throws Exception {
        String value = rpc("test -f " + remote + " && stat -c '%s' " + remote).trim();
        long size;
        try { size = Long.parseLong(value); } catch (NumberFormatException e) { throw new IOException("remote file unavailable"); }
        if (size < 1024 || size > 8L * 1024 * 1024) throw new IOException("remote file size outside bounds");
        System.out.println("SIZE=" + size); System.out.flush();
        int chunks = (int) ((size + BLOCK - 1) / BLOCK);
        for (int i = 0; i < chunks; i++) {
            String encoded = rpc("dd if=" + remote + " bs=" + BLOCK + " skip=" + i + " count=1 2>/dev/null | base64");
            System.out.print(encoded.replaceAll("\\s+", "")); System.out.flush();
        }
        if (!Long.toString(size).equals(rpc("stat -c '%s' " + remote).trim())) throw new IOException("remote file size changed during read");
        System.out.println("\nEND");
    }

    private static byte[] readAll(File file) throws IOException {
        try (FileInputStream in = new FileInputStream(file); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[32768]; int n;
            while ((n = in.read(buffer)) >= 0) { if (n > 0) { out.write(buffer, 0, n); if (out.size() > 8 * 1024 * 1024) throw new IOException("input limit"); } }
            return out.toByteArray();
        }
    }
    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(); for (byte b : bytes) out.append(String.format(java.util.Locale.ROOT, "%02x", b & 255)); return out.toString();
    }
    private static String rpc(String command) throws IOException {
        if (command.length() > 12000) throw new IOException("command bound");
        int id = (++session) & 65535;
        ByteArrayOutputStream payload = new ByteArrayOutputStream(), header = new ByteArrayOutputStream();
        header.write(8); varint(header, 0x7e710000L + id); field(payload, 1, header.toByteArray());
        field(payload, 2, "shell".getBytes(StandardCharsets.UTF_8)); field(payload, 2, command.getBytes(StandardCharsets.UTF_8));
        try (Socket socket = new Socket()) {
            socket.bind(new InetSocketAddress(SOURCE, 0)); socket.connect(new InetSocketAddress(DEVICE, 30510), 1500); socket.setSoTimeout(5000);
            DataOutputStream out = new DataOutputStream(socket.getOutputStream());
            out.writeShort(0x101); out.writeShort(0x211); out.writeInt(8 + payload.size()); out.writeShort(0x7e71); out.writeShort(id); out.write(new byte[] {1, 0, 0, 0}); payload.writeTo(out); out.flush();
            DataInputStream in = new DataInputStream(socket.getInputStream());
            int service = in.readUnsignedShort(), method = in.readUnsignedShort(), size = in.readInt(); int client = in.readUnsignedShort(), responseId = in.readUnsignedShort();
            int protocol = in.readUnsignedByte(), version = in.readUnsignedByte(), type = in.readUnsignedByte(), rc = in.readUnsignedByte();
            if (service != 0x101 || method != 0x211 || client != 0x7e71 || responseId != id || protocol != 1 || version != 0 || type != 0x80 || rc != 0 || size < 8 || size > 65528) throw new IOException("management response rejected");
            byte[] body = new byte[size - 8]; in.readFully(body); return output(body);
        }
    }
    private static String output(byte[] bytes) throws IOException {
        StringBuilder result = new StringBuilder(); int[] pos = {0};
        while (pos[0] < bytes.length) { long tag = varint(bytes, pos); int wire = (int) tag & 7; byte[] sub = skip(bytes, pos, wire);
            if ((tag >>> 3) == 2 && wire == 2) { int[] inner = {0}; while (inner[0] < sub.length) { long field = varint(sub, inner); int type = (int) field & 7; byte[] value = skip(sub, inner, type); if (type == 2) result.append(new String(value, StandardCharsets.UTF_8)); } }
        } return result.toString();
    }
    private static void field(OutputStream out, int number, byte[] value) throws IOException { varint(out, number * 8L + 2); varint(out, value.length); out.write(value); }
    private static void varint(OutputStream out, long value) throws IOException { while (value > 127) { out.write(((int) value & 127) | 128); value >>>= 7; } out.write((int) value); }
    private static long varint(byte[] bytes, int[] pos) throws IOException { long value = 0; for (int shift = 0; shift < 64; shift += 7) { if (pos[0] >= bytes.length) throw new EOFException(); int b = bytes[pos[0]++] & 255; value |= (long) (b & 127) << shift; if ((b & 128) == 0) return value; } throw new IOException("varint bound"); }
    private static byte[] skip(byte[] bytes, int[] pos, int wire) throws IOException { if (wire == 0) { varint(bytes, pos); return new byte[0]; } long length = wire == 2 ? varint(bytes, pos) : wire == 1 ? 8 : wire == 5 ? 4 : -1; if (length < 0 || length > bytes.length - pos[0]) throw new IOException("protobuf bound"); int start = pos[0]; pos[0] += (int) length; return Arrays.copyOfRange(bytes, start, pos[0]); }

    private static final class Base64Encoder {
        static String encode(byte[] bytes) { return java.util.Base64.getEncoder().encodeToString(bytes); }
    }
}
