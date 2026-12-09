# Gate self-check list (mapped to SPEC K1–K8)

- [ ] K1 — Every registered action carries a trigger source (cron / event /
      self-initiated); user-instructed actions are not double-reviewed here.
- [ ] K2 — The classification table names the four gated classes and the
      read-only/internal whitelist; unclassified actions are gated.
- [ ] K3 — Pending, rejected and expired actions cannot execute; no
      default-allow fallback exists anywhere in the code path.
- [ ] K4 — Approve is single-action only; reject requires a reason;
      long-lived authorizations are separate rule entries with scope+expiry.
- [ ] K5 — Audit lines are append-only and carry all SPEC §5 fields,
      including a recomputable content hash.
- [ ] K6 — Send-class approvals still route through the C-01 send gate;
      this gate holds no sending rights.
- [ ] K7 — The pending queue and decision history read back on demand;
      pending actions expire at their TTL and are marked `expired`.
- [ ] K8 — The reference implementation uses synthetic data only: no real
      accounts, no real sends, no payment channels.
