#!/usr/bin/env python3
"""SPEC section 19 server-group failover on a REAL external broker
(HiveMQ Cloud): presence/LWT + heartbeat + switch-announce topics over
TLS, wrapped-context sync, epoch fencing, rekey, state continuity.

Credentials from environment only (never printed):
  RELAY_EXTERNAL_BROKER_HOST / _PORT / _TLS
  RELAY_EXTERNAL_BROKER_CLIENT_USERNAME / _CLIENT_PASSWORD
  RELAY_EXTERNAL_BROKER_SERVER_USERNAME / _SERVER_PASSWORD
Backup server reuses the server account with a different MQTT client_id
until a dedicated Muse_Server2 account exists.

Heartbeat interval is 1s here for test speed (production default 30s,
SPEC 19.6); failure threshold is 3 consecutive misses.
"""
import os
import queue
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from relay_sdk_core.common import (Identity, MqttConn, SessionCrypto,
                              decrypt_envelope, make_encrypted_envelope,
                              new_id)
from relay_sdk_core.server_group import (CertificateError, EpochAuthority,
                                    EpochError, GroupClient, ServerGroup,
                                    SimulatedServerNode,
                                    issue_member_certificate, make_kv_payload,
                                    make_switch_announcement)

HB_INTERVAL = 1.0
passed = failed = 0
lat = {}


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS {name} {extra}", flush=True)
    else:
        failed += 1
        print(f"  FAIL {name} {extra}", flush=True)


def env_cfg():
    g = os.environ.get
    cfg = {
        "host": g("RELAY_EXTERNAL_BROKER_HOST"),
        "port": int(g("RELAY_EXTERNAL_BROKER_PORT", "8883")),
        "tls": g("RELAY_EXTERNAL_BROKER_TLS", "1") == "1",
        "client_user": g("RELAY_EXTERNAL_BROKER_CLIENT_USERNAME")
        or g("RELAY_EXTERNAL_BROKER_USERNAME"),
        "client_pw": g("RELAY_EXTERNAL_BROKER_CLIENT_PASSWORD")
        or g("RELAY_EXTERNAL_BROKER_PASSWORD"),
        "server_user": g("RELAY_EXTERNAL_BROKER_SERVER_USERNAME")
        or g("RELAY_EXTERNAL_BROKER_USERNAME"),
        "server_pw": g("RELAY_EXTERNAL_BROKER_SERVER_PASSWORD")
        or g("RELAY_EXTERNAL_BROKER_PASSWORD"),
    }
    missing = [k for k, v in cfg.items() if not v]
    return cfg, missing


RUN = new_id("sg-")
BASE = f"relay/sg-hivemq-{RUN}"
T = {
    "presence": BASE + "/presence/{sid}",
    "heartbeat": BASE + "/heartbeat/{sid}",
    "announce": BASE + "/announce",
    "connect": BASE + "/connect/{sid}",
    "connect_ack": BASE + "/connect-ack",
    "inbox": BASE + "/inbox/{sid}",
    "resp": BASE + "/resp",
    "sync": BASE + "/sync/{sid}",
    "sync_ack": BASE + "/sync-ack",
    "rogue": BASE + "/rogue-join",
}


def connect_retry(conn, label, timeout=20):
    t0 = time.time()
    try:
        conn.connect(timeout=timeout)
    except Exception as e:
        print(f"  .. {label} first connect failed ({type(e).__name__}), "
              f"retrying", flush=True)
        conn.connect(timeout=timeout)
    lat[f"connect_{label}_ms"] = int((time.time() - t0) * 1000)
    print(f"  connected {label} in {lat[f'connect_{label}_ms']} ms",
          flush=True)
    return conn


class ServerEndpoint:
    """A group server node reachable over real MQTT topics."""

    def __init__(self, node, cfg, client_pub):
        self.node = node
        self.sid = node.server_id
        self.client_pub = client_pub
        self.stop_hb = threading.Event()
        self.conn = MqttConn(
            f"{RUN}-{self.sid}", cfg["host"], cfg["port"],
            cfg["server_user"], cfg["server_pw"], tls=cfg["tls"],
            on_message=self._on_msg, keepalive=10,
            will_topic=T["presence"].format(sid=self.sid),
            will_payload={"server_id": self.sid, "online": False,
                          "source": "lwt"},
            will_qos=1, will_retain=True)

    def start(self):
        connect_retry(self.conn, self.sid)
        self.conn.subscribe(T["connect"].format(sid=self.sid))
        self.conn.subscribe(T["inbox"].format(sid=self.sid))
        self.conn.subscribe(T["sync"].format(sid=self.sid))
        time.sleep(0.5)
        self.conn.publish(T["presence"].format(sid=self.sid),
                          {"server_id": self.sid, "online": True,
                           "source": "presence"}, retain=True)
        threading.Thread(target=self._hb_loop, daemon=True).start()
        return self

    def _hb_loop(self):
        while not self.stop_hb.wait(HB_INTERVAL):
            if self.node.alive:
                self.conn.publish(T["heartbeat"].format(sid=self.sid),
                                  {"server_id": self.sid,
                                   "ts": int(time.time() * 1000)})

    def _on_msg(self, topic, payload, props):
        try:
            if topic == T["connect"].format(sid=self.sid):
                eph = self.node.accept_connection(
                    payload["client_id"], payload["session_id"],
                    payload["client_eph_pub"], payload["match_id"],
                    payload["epoch"])
                self.conn.publish(T["connect_ack"],
                                  {"server_id": self.sid,
                                   "epoch": payload["epoch"],
                                   "server_eph_pub": eph})
            elif topic == T["inbox"].format(sid=self.sid):
                resp = self.node.handle_txn(self.client_pub, payload["env"])
                self.conn.publish(T["resp"],
                                  {"server_id": self.sid, "env": resp})
            elif topic == T["sync"].format(sid=self.sid):
                st = self.node.sync_wrapped_context(payload["wrapped"])
                self.conn.publish(T["sync_ack"],
                                  {"server_id": self.sid, "seq": st["seq"],
                                   "quota_used": st["quota_used"]})
        except Exception as e:
            print(f"  .. {self.sid} handler error {type(e).__name__}: {e}",
                  flush=True)

    def kill_ungraceful(self):
        """Simulate a crashed primary: stop heartbeats, destroy session
        crypto, drop the TCP socket WITHOUT an MQTT DISCONNECT so the
        broker publishes the Last Will."""
        self.stop_hb.set()
        self.node.kill()
        sock = getattr(self.conn.client, "_sock", None)
        try:
            if sock is not None:
                sock.close()
        except Exception:
            pass
        try:
            self.conn.client.loop_stop()
        except Exception:
            pass


class MqttGroupClient(GroupClient):
    """GroupClient with connect/txn transport over real MQTT topics.
    Presence/LWT, heartbeat and announce messages arrive on the broker
    and feed mark_presence / record_heartbeat / failover."""

    def __init__(self, *a, cfg=None, **kw):
        super().__init__(*a, **kw)
        self.cfg = cfg
        self.events = queue.Queue()
        self.last_hb = {}
        self.presence_log = []       # (server_id, online, source, t)
        self.rejections = []         # (kind, reason)
        self._ack_wait = {}
        self._resp_wait = {}
        self.conn = MqttConn(
            f"{RUN}-{self.client_id}", cfg["host"], cfg["port"],
            cfg["client_user"], cfg["client_pw"], tls=cfg["tls"],
            on_message=self._on_msg, keepalive=30)

    # -- MQTT wiring ------------------------------------------------------
    def start(self):
        connect_retry(self.conn, self.client_id)
        self.conn.subscribe(BASE + "/presence/+")
        self.conn.subscribe(BASE + "/heartbeat/+")
        self.conn.subscribe(T["announce"])
        self.conn.subscribe(T["connect_ack"])
        self.conn.subscribe(T["resp"])
        self.conn.subscribe(T["sync_ack"])
        self.conn.subscribe(T["rogue"])
        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._hb_monitor, daemon=True).start()
        time.sleep(0.5)
        return self

    def _on_msg(self, topic, payload, props):
        now = time.time()
        if "/presence/" in topic:
            sid = payload.get("server_id")
            self.presence_log.append(
                (sid, payload.get("online"), payload.get("source"), now))
            self.mark_presence(sid, bool(payload.get("online")),
                               source=payload.get("source", "presence"))
        elif "/heartbeat/" in topic:
            sid = payload.get("server_id")
            self.last_hb[sid] = now
            self.record_heartbeat(sid, True)
        elif topic == T["announce"]:
            if payload.get("server_id"):   # ignore retained-clear empties
                self.events.put(("announce", payload, now))
        elif topic == T["rogue"]:
            self.events.put(("rogue", payload, now))
        elif topic == T["connect_ack"]:
            ev = self._ack_wait.get((payload.get("server_id"),
                                     payload.get("epoch")))
            if ev:
                ev[1].update(payload)
                ev[0].set()
        elif topic == T["resp"]:
            env = payload.get("env") or {}
            ev = self._resp_wait.get(env.get("txn_id"))
            if ev:
                ev[1].update(payload)
                ev[0].set()
        elif topic == T["sync_ack"]:
            ev = self._ack_wait.get(("sync", payload.get("server_id")))
            if ev:
                ev[1].update(payload)
                ev[0].set()

    def _worker(self):
        while True:
            kind, payload, arrived = self.events.get()
            try:
                if kind == "announce":
                    t0 = time.time()
                    prev = self.active_server
                    self.failover(payload)
                    lat[f"announce_to_switch_epoch{payload.get('epoch')}_ms"] \
                        = int((time.time() - t0) * 1000)
                    key = f"announce_to_switch_epoch{payload.get('epoch')}_ms"
                    print(f"  .. announce epoch {payload.get('epoch')}: "
                          f"{prev} -> {self.active_server} "
                          f"({lat[key]} ms)", flush=True)
                elif kind == "rogue":
                    rogue = Identity(payload["server_id"])
                    node = SimulatedServerNode(rogue, payload.get("cert"),
                                               group=self.group)
                    self.register_node(node)   # must raise: no certificate
                    self.rejections.append(("rogue", "ACCEPTED?!"))
            except (EpochError, CertificateError) as e:
                self.rejections.append((kind, str(e)))
                print(f"  .. rejected {kind}: {e}", flush=True)
            except Exception as e:
                self.rejections.append((kind, f"{type(e).__name__}: {e}"))
                print(f"  .. {kind} error {type(e).__name__}: {e}",
                      flush=True)

    def _hb_monitor(self):
        """Count missed heartbeat intervals for the active server and
        feed record_heartbeat(False) until the threshold marks it down."""
        while True:
            time.sleep(0.2)
            sid = self.active_server
            if not sid or sid in self.down and \
                    self._hb_failures.get(sid, 0) >= \
                    self.heartbeat_fail_threshold:
                continue
            last = self.last_hb.get(sid)
            if last is None:
                continue
            age = time.time() - last
            failures = self._hb_failures.get(sid, 0)
            if age > (failures + 1) * HB_INTERVAL + 0.2:
                if self.record_heartbeat(sid, False):
                    print(f"  .. heartbeat threshold reached for {sid} "
                          f"({self.heartbeat_fail_threshold} misses, "
                          f"age {age:.1f}s)", flush=True)

    # -- transport overrides ------------------------------------------------
    def _connect(self, server_id, epoch):
        crypto = SessionCrypto("client", self.match_id, self.client_id,
                               server_id)
        ev, box = threading.Event(), {}
        self._ack_wait[(server_id, epoch)] = (ev, box)
        self.conn.publish(T["connect"].format(sid=server_id), {
            "client_id": self.client_id, "session_id": self.session_id,
            "client_eph_pub": crypto.eph_pub_b64, "match_id": self.match_id,
            "epoch": epoch})
        if not ev.wait(20):
            raise TimeoutError(f"connect-ack from {server_id} timed out")
        transcript = {"group_id": self.group.group_id, "epoch": epoch,
                      "client_id": self.client_id, "server_id": server_id,
                      "session_id": self.session_id}
        crypto.derive(box["server_eph_pub"], transcript)
        if self.crypto:
            self.crypto.destroy()    # old session key destroyed on rekey
        self.crypto = crypto
        self.active_server = server_id
        return server_id

    def send_txn(self, txn_id, payload):
        node = self.nodes[self.active_server]
        self.fence.check_message_epoch(node.epoch, self.active_server)
        self.begin_txn(txn_id)
        env = make_encrypted_envelope(
            self.identity, self.crypto, txn_id, "prepare-request",
            self.client_id, self.active_server, payload)
        ev, box = threading.Event(), {}
        self._resp_wait[txn_id] = (ev, box)
        t0 = time.time()
        self.conn.publish(T["inbox"].format(sid=self.active_server),
                          {"env": env})
        if not ev.wait(20):
            self.pending_txns.pop(txn_id, None)
            self.failed_txns[txn_id] = "transport_failed_not_retried"
            raise TimeoutError(f"txn {txn_id} response timed out")
        lat[f"{txn_id}_rtt_ms"] = int((time.time() - t0) * 1000)
        dec = decrypt_envelope(
            Identity.from_pub(self.active_server, node.identity.pub_b64),
            self.crypto, box["env"], "process-response")
        self.pending_txns.pop(txn_id, None)
        self.completed_txns.add(txn_id)
        return dec["payload"]

    def sync_context_via_mqtt(self, target_sid):
        node = self.nodes[self.active_server]
        wrapped = self.group.wrap(
            node.store.snapshot(self.client_id, self.session_id))
        ev, box = threading.Event(), {}
        self._ack_wait[("sync", target_sid)] = (ev, box)
        t0 = time.time()
        self.conn.publish(T["sync"].format(sid=target_sid),
                          {"wrapped": wrapped})
        if not ev.wait(20):
            raise TimeoutError("sync-ack timed out")
        lat["wrapped_sync_ms"] = int((time.time() - t0) * 1000)
        return box


def wait_for(desc, fn, timeout=25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if fn():
            return time.time() - t0
        time.sleep(0.1)
    raise TimeoutError(f"wait_for {desc} timed out after {timeout}s")


def main():
    cfg, missing = env_cfg()
    if missing:
        print(f"MISSING env config: {missing} (passwords not shown)")
        return 2
    print(f"=== SPEC 19 server-group failover on real broker "
          f"{cfg['host']}:{cfg['port']} tls={cfg['tls']} run={RUN} ===")
    print(f"accounts: client={cfg['client_user']} server={cfg['server_user']} "
          f"(backup reuses server account, different client_id; "
          f"password not shown)")
    print(f"topics base: {BASE}  heartbeat={HB_INTERVAL}s threshold=3")

    market = Identity("marketplace")
    market_pub = Identity.from_pub("marketplace", market.pub_b64)
    group = ServerGroup("group-hivemq", "seller-1", market_pub)
    client_idn = Identity("client-1")
    primary_idn, backup_idn = Identity("server-1"), Identity("server-2")
    far = int(time.time() * 1000) + 3_600_000
    cert1 = issue_member_certificate(
        market, "seller-1", "server-1", primary_idn.pub_b64, "primary", 0,
        "group-hivemq", far, topic=BASE)
    cert2 = issue_member_certificate(
        market, "seller-1", "server-2", backup_idn.pub_b64, "backup", 1,
        "group-hivemq", far, topic=BASE)
    group.add_member(cert1)
    group.add_member(cert2)
    primary_node = SimulatedServerNode(primary_idn, cert1, group=group)
    backup_node = SimulatedServerNode(backup_idn, cert2, group=group)
    primary_node.store.open_session("client-1", "session-1", quota_total=10)

    client_pub = Identity.from_pub("client-1", client_idn.pub_b64)
    primary = ServerEndpoint(primary_node, cfg, client_pub).start()
    backup = ServerEndpoint(backup_node, cfg, client_pub).start()

    authority = EpochAuthority(market)
    lease1 = authority.issue_epoch("group-hivemq", "server-1")
    announce1 = make_switch_announcement(primary_idn, lease1)
    primary.conn.publish(T["announce"], announce1, retain=True)
    print("  primary published retained epoch-1 switch announcement")

    client = MqttGroupClient(client_idn, group, session_id="session-1",
                             heartbeat_fail_threshold=3,
                             heartbeat_interval_s=HB_INTERVAL, cfg=cfg)
    client.register_node(primary_node)
    client.register_node(backup_node)
    client.start()
    try:
        wait_for("initial connect to primary",
                 lambda: client.active_server == "server-1")
        check("client connected to primary via announce topic (epoch 1)",
              client.fence.current_epoch == 1)
        check("presence online seen for both servers",
              {"server-1", "server-2"} <=
              {s for s, on, _, _ in client.presence_log if on})
        fp1 = client.session_key_fingerprint

        payload = make_kv_payload(
            "POST", "/demo", headers=[["x-a", "1"], ["x-a", "2"]],
            query=[["q", "v"]], body=b"\x00\x01binary")
        resp1 = client.send_txn("txn-1", payload)
        check("txn-1 completed on primary over MQTT",
              resp1.get("server_id") == "server-1"
              and resp1.get("state_seq") == 1,
              f"rtt={lat.get('txn-1_rtt_ms')} ms")
        st = primary_node.store.get_state("client-1", "session-1")
        check("primary KV state: seq=1 quota_used=1 last_txn=txn-1",
              st["seq"] == 1 and st["quota_used"] == 1
              and st["kv"].get("last_txn") == "txn-1")

        ack = client.sync_context_via_mqtt("server-2")
        bst = backup_node.store.get_state("client-1", "session-1")
        check("wrapped context synced to backup via MQTT (seq/quota/kv)",
              ack.get("seq") == 1 and bst["quota_used"] == 1
              and bst["kv"].get("last_txn") == "txn-1",
              f"{lat.get('wrapped_sync_ms')} ms")

        client.begin_txn("txn-pending")
        print("  txn-pending in flight; killing primary ungracefully...")
        t_kill = time.time()
        primary.kill_ungraceful()
        wait_for("LWT presence offline",
                 lambda: any(s == "server-1" and not on and src == "lwt"
                             for s, on, src, _ in client.presence_log))
        lwt_t = [t for s, on, src, t in client.presence_log
                 if s == "server-1" and not on and src == "lwt"][0]
        lat["lwt_detect_ms"] = int((lwt_t - t_kill) * 1000)
        check("broker published LWT, client marked primary down",
              "server-1" in client.down,
              f"detect={lat['lwt_detect_ms']} ms")
        wait_for("heartbeat threshold",
                 lambda: client._hb_failures.get("server-1", 0) >= 3,
                 timeout=15)
        lat["heartbeat_threshold_ms"] = int((time.time() - t_kill) * 1000)
        check("heartbeat consecutive-miss threshold reached (3)",
              True, f"{lat['heartbeat_threshold_ms']} ms after kill")

        lease2 = authority.issue_epoch("group-hivemq", "server-2")
        announce2 = make_switch_announcement(
            backup_idn, lease2, prev_server_id="server-1")
        t_ann = time.time()
        backup.conn.publish(T["announce"], announce2, retain=True)
        wait_for("switch to backup",
                 lambda: client.active_server == "server-2")
        lat["announce_publish_to_active_ms"] = \
            int((time.time() - t_ann) * 1000)
        check("client switched to backup on epoch-2 announcement",
              client.fence.current_epoch == 2,
              f"{lat['announce_publish_to_active_ms']} ms")
        check("rekey: session key fingerprint changed",
              client.session_key_fingerprint not in (None, fp1))
        check("unfinished txn marked failed, not retried",
              client.failed_txns.get("txn-pending")
              == "failover_unfinished_not_retried")
        try:
            client.begin_txn("txn-pending")
            check("retry of failed txn rejected", False)
        except Exception as e:
            check("retry of failed txn rejected", True, f"({e})")

        resp2 = client.send_txn("txn-2", payload)
        bst = backup_node.store.get_state("client-1", "session-1")
        check("txn-2 completed on backup, seq 1->2, quota 1->2",
              resp2.get("server_id") == "server-2"
              and resp2.get("state_seq") == 2 and bst["quota_used"] == 2,
              f"rtt={lat.get('txn-2_rtt_ms')} ms")

        # Old-epoch announcement replayed on the real broker.
        backup.conn.publish(T["announce"], announce1)
        wait_for("stale epoch rejection",
                 lambda: any(k == "announce" and "stale epoch" in r
                             for k, r in client.rejections))
        check("old epoch-1 announcement rejected on broker", True)
        check("still on backup after stale announcement",
              client.active_server == "server-2")

        # Rogue server without a member certificate announces itself.
        rogue_conn = MqttConn(f"{RUN}-rogue", cfg["host"], cfg["port"],
                              cfg["server_user"], cfg["server_pw"],
                              tls=cfg["tls"])
        connect_retry(rogue_conn, "rogue")
        rogue_conn.publish(T["rogue"],
                           {"server_id": "server-rogue", "cert": None})
        wait_for("rogue rejection",
                 lambda: any(k == "rogue" for k, _ in client.rejections))
        rogue_reason = [r for k, r in client.rejections if k == "rogue"][0]
        check("no-certificate server rejected on broker",
              "missing_certificate" in rogue_reason, f"({rogue_reason})")
        rogue_conn.disconnect()
    finally:
        # Clear retained presence/announce so the cluster stays clean.
        for conn, topics in (
                (backup.conn, [T["presence"].format(sid="server-2"),
                               T["presence"].format(sid="server-1"),
                               T["announce"]]),
                (client.conn, [])):
            for topic in topics:
                try:
                    conn.client.publish(topic, b"", qos=1, retain=True)
                except Exception:
                    pass
        time.sleep(0.5)
        backup.stop_hb.set()
        for conn in (backup.conn, client.conn):
            try:
                conn.disconnect()
            except Exception:
                pass

    print("latencies: " + ", ".join(f"{k}={v}" for k, v in lat.items()))
    print(f"server-group HiveMQ: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
