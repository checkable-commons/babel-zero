#!/usr/bin/env node
/**
 * Babel-Zero Target Adapter: Node.js V8 Date.parse / new Date()
 * Mode: --mode date | temporal_instant | temporal_zdt
 */
import readline from 'node:readline';

const modeArgIdx = process.argv.indexOf('--mode');
const mode = modeArgIdx >= 0 ? process.argv[modeArgIdx + 1] : 'date';

function getMeta() {
  if (mode === 'temporal_instant') {
    return {
      engine_id: 'node_temporal_instant',
      name: 'Node.js Temporal.Instant',
      ecosystem: 'JavaScript / V8',
      version: `Node.js ${process.version} (V8 ${process.versions.v8}, --harmony-temporal)`,
      api: 'Temporal.Instant.from(s)',
      claimed_specs: ['rfc3339', 'rfc9557', 'iso8601', 'tc39_temporal'],
      supports_rfc9557: true,
      notes: 'TC39 Temporal Instant parser in V8 (RFC 9557 / IXDTF aware, nanosecond precision).',
    };
  }
  if (mode === 'temporal_zdt') {
    return {
      engine_id: 'node_temporal_zdt',
      name: 'Node.js Temporal.ZonedDateTime',
      ecosystem: 'JavaScript / V8',
      version: `Node.js ${process.version} (V8 ${process.versions.v8}, --harmony-temporal)`,
      api: 'Temporal.ZonedDateTime.from(s)',
      claimed_specs: ['rfc9557', 'tc39_temporal'],
      supports_rfc9557: true,
      notes: 'TC39 Temporal ZonedDateTime parser (requires bracketed time zone annotation per RFC 9557).',
    };
  }
  return {
    engine_id: 'node_date',
    name: 'Node.js V8 Date.parse',
    ecosystem: 'JavaScript / V8',
    version: `Node.js ${process.version} (V8 ${process.versions.v8})`,
    api: 'new Date(s)',
    claimed_specs: ['ecma262', 'iso8601_subset'],
    supports_rfc9557: false,
    notes: 'ECMA-262 Date Time String Format + V8 legacy fallback parser; millisecond precision.',
  };
}

function errRes(err) {
  return {
    status: 'err',
    epoch_ns: null,
    utc_iso: null,
    local_ymd: null,
    utc_ymd: null,
    offset_seconds: null,
    offset_kind: null,
    tz_annotation: null,
    raw: null,
    error: String(err && err.message ? `${err.name}: ${err.message}` : err),
  };
}

function formatUtcFromBigIntNs(epochNs) {
  // Handle negative and positive nanosecond instants cleanly using Temporal if available or Date
  if (typeof Temporal !== 'undefined') {
    const inst = Temporal.Instant.fromEpochNanoseconds(epochNs);
    const zdt = inst.toZonedDateTimeISO('UTC');
    const y = zdt.year < 0
      ? `-${String(-zdt.year).padStart(6, '0')}`
      : (zdt.year > 9999 ? `+${String(zdt.year).padStart(6, '0')}` : String(zdt.year).padStart(4, '0'));
    const mo = String(zdt.month).padStart(2, '0');
    const d = String(zdt.day).padStart(2, '0');
    const h = String(zdt.hour).padStart(2, '0');
    const mi = String(zdt.minute).padStart(2, '0');
    const sc = String(zdt.second).padStart(2, '0');
    const sub = String(zdt.millisecond * 1_000_000 + zdt.microsecond * 1_000 + zdt.nanosecond).padStart(9, '0');
    return {
      utc_ymd: `${y}-${mo}-${d}`,
      utc_iso: `${y}-${mo}-${d}T${h}:${mi}:${sc}.${sub}Z`,
    };
  }
  const ms = Number(epochNs / 1_000_000n);
  const d = new Date(ms);
  const iso = d.toISOString();
  const ymd = iso.slice(0, iso.indexOf('T'));
  return {
    utc_ymd: ymd,
    utc_iso: iso.replace('Z', '000000Z'),
  };
}

function parseDate(s) {
  try {
    const ms = Date.parse(s);
    if (Number.isNaN(ms)) {
      return errRes('Invalid Date (NaN)');
    }
    const d = new Date(ms);
    const iso = d.toISOString();
    const epochNs = BigInt(Math.trunc(ms)) * 1_000_000n;
    const tIdx = iso.indexOf('T');
    const utcYmd = iso.slice(0, tIdx);
    return {
      status: 'ok',
      epoch_ns: epochNs.toString(),
      utc_iso: iso.replace('Z', '000000Z'),
      local_ymd: utcYmd,
      utc_ymd: utcYmd,
      offset_seconds: 0,
      offset_kind: 'normalized_to_utc',
      tz_annotation: null,
      raw: iso,
      error: null,
    };
  } catch (e) {
    return errRes(e);
  }
}

function parseTemporalInstant(s) {
  try {
    const inst = Temporal.Instant.from(s);
    const ns = inst.epochNanoseconds;
    const fmt = formatUtcFromBigIntNs(ns);
    return {
      status: 'ok',
      epoch_ns: ns.toString(),
      utc_iso: fmt.utc_iso,
      local_ymd: fmt.utc_ymd,
      utc_ymd: fmt.utc_ymd,
      offset_seconds: 0,
      offset_kind: 'normalized_to_utc',
      tz_annotation: null,
      raw: inst.toString(),
      error: null,
    };
  } catch (e) {
    return errRes(e);
  }
}

function parseTemporalZdt(s) {
  try {
    const zdt = Temporal.ZonedDateTime.from(s);
    const ns = zdt.epochNanoseconds;
    const fmt = formatUtcFromBigIntNs(ns);
    const y = zdt.year < 0
      ? `-${String(-zdt.year).padStart(6, '0')}`
      : (zdt.year > 9999 ? `+${String(zdt.year).padStart(6, '0')}` : String(zdt.year).padStart(4, '0'));
    const localYmd = `${y}-${String(zdt.month).padStart(2, '0')}-${String(zdt.day).padStart(2, '0')}`;
    const offSec = Math.trunc(zdt.offsetNanoseconds / 1_000_000_000);
    return {
      status: 'ok',
      epoch_ns: ns.toString(),
      utc_iso: fmt.utc_iso,
      local_ymd: localYmd,
      utc_ymd: fmt.utc_ymd,
      offset_seconds: offSec,
      offset_kind: 'explicit',
      tz_annotation: zdt.timeZoneId,
      raw: zdt.toString(),
      error: null,
    };
  } catch (e) {
    return errRes(e);
  }
}

if (process.argv.includes('--meta')) {
  console.log(JSON.stringify(getMeta()));
  process.exit(0);
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  const req = JSON.parse(trimmed);
  let res;
  if (mode === 'temporal_instant') res = parseTemporalInstant(req.input);
  else if (mode === 'temporal_zdt') res = parseTemporalZdt(req.input);
  else res = parseDate(req.input);
  res.id = req.id;
  process.stdout.write(JSON.stringify(res) + '\n');
});
