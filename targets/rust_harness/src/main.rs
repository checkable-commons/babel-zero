use serde::{Deserialize, Serialize};
use std::env;
use std::io::{self, BufRead, Write};
use std::str::FromStr;

#[derive(Deserialize)]
struct Request {
    id: String,
    input: String,
}

#[derive(Serialize)]
struct Meta {
    engine_id: &'static str,
    name: &'static str,
    ecosystem: &'static str,
    version: String,
    api: &'static str,
    claimed_specs: Vec<&'static str>,
    supports_rfc9557: bool,
    notes: &'static str,
}

#[derive(Serialize)]
struct Response {
    id: String,
    status: &'static str,
    epoch_ns: Option<String>,
    utc_iso: Option<String>,
    local_ymd: Option<String>,
    utc_ymd: Option<String>,
    offset_seconds: Option<i32>,
    offset_kind: Option<&'static str>,
    tz_annotation: Option<String>,
    raw: Option<String>,
    error: Option<String>,
}

fn err_resp(id: String, err: String) -> Response {
    Response {
        id,
        status: "err",
        epoch_ns: None,
        utc_iso: None,
        local_ymd: None,
        utc_ymd: None,
        offset_seconds: None,
        offset_kind: None,
        tz_annotation: None,
        raw: None,
        error: Some(err),
    }
}

fn format_year(y: i32) -> String {
    if y < 0 {
        format!("-{:06}", -y)
    } else if y > 9999 {
        format!("+{:06}", y)
    } else {
        format!("{:04}", y)
    }
}

fn parse_chrono(id: String, s: &str) -> Response {
    use chrono::{Datelike, Timelike, Utc};
    match chrono::DateTime::parse_from_rfc3339(s) {
        Ok(dt) => {
            let utc = dt.with_timezone(&Utc);
            let secs = utc.timestamp() as i128;
            let nanos = utc.timestamp_subsec_nanos() as i128;
            // chrono represents leap seconds with subsec_nanos in 1_000_000_000..2_000_000_000!
            // Record exact nanos cleanly; note if nanos >= 1_000_000_000 (leap second)!
            let epoch_ns = secs * 1_000_000_000i128 + nanos;
            let utc_ymd = format!("{}-{:02}-{:02}", format_year(utc.year()), utc.month(), utc.day());
            let local_ymd = format!("{}-{:02}-{:02}", format_year(dt.year()), dt.month(), dt.day());
            let (sec_display, sub_display) = if nanos >= 1_000_000_000 {
                (60u32, (nanos - 1_000_000_000) as u32)
            } else {
                (utc.second(), nanos as u32)
            };
            let utc_iso = format!(
                "{}T{:02}:{:02}:{:02}.{:09}Z",
                utc_ymd,
                utc.hour(),
                utc.minute(),
                sec_display,
                sub_display
            );
            let off_sec = dt.offset().local_minus_utc();
            let off_kind = if off_sec == 0 && (s.ends_with('Z') || s.ends_with('z')) {
                "utc_z_normalized"
            } else if off_sec == 0 && s.contains("-00:00") {
                "normalized_to_utc"
            } else {
                "explicit"
            };
            Response {
                id,
                status: "ok",
                epoch_ns: Some(epoch_ns.to_string()),
                utc_iso: Some(utc_iso),
                local_ymd: Some(local_ymd),
                utc_ymd: Some(utc_ymd),
                offset_seconds: Some(off_sec),
                offset_kind: Some(off_kind),
                tz_annotation: None,
                raw: Some(dt.to_rfc3339()),
                error: None,
            }
        }
        Err(e) => err_resp(id, format!("{}", e)),
    }
}

fn epoch_ns_to_utc_fields(epoch_ns: i128) -> (String, String) {
    let total_sec = epoch_ns.div_euclid(1_000_000_000);
    let sub_ns = epoch_ns.rem_euclid(1_000_000_000) as u32;
    let days = total_sec.div_euclid(86400);
    let rem = total_sec.rem_euclid(86400);
    let hour = (rem / 3600) as u32;
    let minute = ((rem % 3600) / 60) as u32;
    let second = (rem % 60) as u32;
    let z = days + 719468;
    let era = z.div_euclid(146097);
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let mut y = (yoe + era * 400) as i32;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let m = (if mp < 10 { mp + 3 } else { mp - 9 }) as u32;
    if m <= 2 {
        y += 1;
    }
    let utc_ymd = format!("{}-{:02}-{:02}", format_year(y), m, d);
    let utc_iso = format!(
        "{}T{:02}:{:02}:{:02}.{:09}Z",
        utc_ymd, hour, minute, second, sub_ns
    );
    (utc_ymd, utc_iso)
}

fn parse_time(id: String, s: &str) -> Response {
    use time::format_description::well_known::Rfc3339;
    use time::OffsetDateTime;
    match OffsetDateTime::parse(s, &Rfc3339) {
        Ok(dt) => {
            let epoch_ns = dt.unix_timestamp_nanos();
            let local_ymd = format!(
                "{}-{:02}-{:02}",
                format_year(dt.year()),
                u8::from(dt.month()),
                dt.day()
            );
            let (utc_ymd, utc_iso, note_suffix) = match dt.checked_to_offset(time::UtcOffset::UTC) {
                Some(utc) => {
                    let ymd = format!(
                        "{}-{:02}-{:02}",
                        format_year(utc.year()),
                        u8::from(utc.month()),
                        utc.day()
                    );
                    let iso = format!(
                        "{}T{:02}:{:02}:{:02}.{:09}Z",
                        ymd,
                        utc.hour(),
                        utc.minute(),
                        utc.second(),
                        utc.nanosecond()
                    );
                    (ymd, iso, "")
                }
                None => {
                    let (ymd, iso) = epoch_ns_to_utc_fields(epoch_ns);
                    (ymd, iso, " [note: to_offset(UTC) overflows year range]")
                }
            };
            let off_sec = dt.offset().whole_seconds();
            let off_kind = if off_sec == 0 && (s.ends_with('Z') || s.ends_with('z')) {
                "utc_z_normalized"
            } else if off_sec == 0 && s.contains("-00:00") {
                "normalized_to_utc"
            } else {
                "explicit"
            };
            let mut raw = dt.format(&Rfc3339).unwrap_or_else(|_| format!("{:?}", dt));
            raw.push_str(note_suffix);
            Response {
                id,
                status: "ok",
                epoch_ns: Some(epoch_ns.to_string()),
                utc_iso: Some(utc_iso),
                local_ymd: Some(local_ymd),
                utc_ymd: Some(utc_ymd),
                offset_seconds: Some(off_sec),
                offset_kind: Some(off_kind),
                tz_annotation: None,
                raw: Some(raw),
                error: None,
            }
        }
        Err(e) => err_resp(id, format!("{}", e)),
    }
}

fn parse_jiff_ts(id: String, s: &str) -> Response {
    match jiff::Timestamp::from_str(s) {
        Ok(ts) => {
            let epoch_ns = ts.as_nanosecond();
            let dt = jiff::tz::TimeZone::UTC.to_datetime(ts);
            let utc_ymd = format!(
                "{}-{:02}-{:02}",
                format_year(dt.year() as i32),
                dt.month(),
                dt.day()
            );
            let utc_iso = format!(
                "{}T{:02}:{:02}:{:02}.{:09}Z",
                utc_ymd,
                dt.hour(),
                dt.minute(),
                dt.second(),
                dt.subsec_nanosecond()
            );
            Response {
                id,
                status: "ok",
                epoch_ns: Some(epoch_ns.to_string()),
                utc_iso: Some(utc_iso),
                local_ymd: Some(utc_ymd.clone()),
                utc_ymd: Some(utc_ymd),
                offset_seconds: Some(0),
                offset_kind: Some("normalized_to_utc"),
                tz_annotation: None,
                raw: Some(ts.to_string()),
                error: None,
            }
        }
        Err(e) => err_resp(id, format!("{}", e)),
    }
}

fn parse_jiff_zoned(id: String, s: &str) -> Response {
    match jiff::ZonedDateTime::from_str(s) {
        Ok(zdt) => {
            let ts = zdt.timestamp();
            let epoch_ns = ts.as_nanosecond();
            let utc_dt = jiff::tz::TimeZone::UTC.to_datetime(ts);
            let utc_ymd = format!(
                "{}-{:02}-{:02}",
                format_year(utc_dt.year() as i32),
                utc_dt.month(),
                utc_dt.day()
            );
            let local_ymd = format!(
                "{}-{:02}-{:02}",
                format_year(zdt.year() as i32),
                zdt.month(),
                zdt.day()
            );
            let utc_iso = format!(
                "{}T{:02}:{:02}:{:02}.{:09}Z",
                utc_ymd,
                utc_dt.hour(),
                utc_dt.minute(),
                utc_dt.second(),
                utc_dt.subsec_nanosecond()
            );
            let off_sec = zdt.offset().seconds();
            let tz_name = zdt
                .time_zone()
                .iana_name()
                .map(|x| x.to_string())
                .or_else(|| Some(format!("{:?}", zdt.time_zone())));
            Response {
                id,
                status: "ok",
                epoch_ns: Some(epoch_ns.to_string()),
                utc_iso: Some(utc_iso),
                local_ymd: Some(local_ymd),
                utc_ymd: Some(utc_ymd),
                offset_seconds: Some(off_sec),
                offset_kind: Some("explicit"),
                tz_annotation: tz_name,
                raw: Some(zdt.to_string()),
                error: None,
            }
        }
        Err(e) => err_resp(id, format!("{}", e)),
    }
}

fn build_meta(mode: &str) -> Meta {
    match mode {
        "chrono" => Meta {
            engine_id: "rust_chrono",
            name: "Rust chrono (RFC 3339)",
            ecosystem: "Rust",
            version: format!("chrono {} (rustc)", env!("CARGO_PKG_VERSION")),
            api: "chrono::DateTime::parse_from_rfc3339(s)",
            claimed_specs: vec!["rfc3339"],
            supports_rfc9557: false,
            notes: "De-facto standard Rust datetime crate; explicitly targets RFC 3339.",
        },
        "time" => Meta {
            engine_id: "rust_time",
            name: "Rust time (RFC 3339)",
            ecosystem: "Rust",
            version: format!("time 0.3 (harness {})", env!("CARGO_PKG_VERSION")),
            api: "time::OffsetDateTime::parse(s, &Rfc3339)",
            claimed_specs: vec!["rfc3339"],
            supports_rfc9557: false,
            notes: "Strict Rust RFC 3339 parser.",
        },
        "jiff_ts" => Meta {
            engine_id: "rust_jiff_ts",
            name: "Rust jiff::Timestamp",
            ecosystem: "Rust",
            version: format!("jiff 0.2 (harness {})", env!("CARGO_PKG_VERSION")),
            api: "jiff::Timestamp::from_str(s)",
            claimed_specs: vec!["rfc3339", "rfc9557", "iso8601"],
            supports_rfc9557: true,
            notes: "Modern Temporal-inspired Rust RFC 3339 / RFC 9557 instant parser.",
        },
        "jiff_zoned" => Meta {
            engine_id: "rust_jiff_zoned",
            name: "Rust jiff::ZonedDateTime",
            ecosystem: "Rust",
            version: format!("jiff 1 (harness {})", env!("CARGO_PKG_VERSION")),
            api: "jiff::ZonedDateTime::from_str(s)",
            claimed_specs: vec!["rfc9557"],
            supports_rfc9557: true,
            notes: "Modern Rust RFC 9557 IXDTF zoned timestamp parser.",
        },
        _ => panic!("Unknown mode: {}", mode),
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut mode = "chrono".to_string();
    let mut show_meta = false;
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--mode" if i + 1 < args.len() => {
                mode = args[i + 1].clone();
                i += 2;
            }
            "--meta" => {
                show_meta = true;
                i += 1;
            }
            _ => i += 1,
        }
    }

    if show_meta {
        let meta = build_meta(&mode);
        println!("{}", serde_json::to_string(&meta).unwrap());
        return;
    }

    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());

    for line in stdin.lock().lines() {
        let line = match line {
            Ok(l) => l,
            Err(_) => break,
        };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let req: Request = serde_json::from_str(trimmed).expect("valid JSON request");
        let resp = match mode.as_str() {
            "chrono" => parse_chrono(req.id, &req.input),
            "time" => parse_time(req.id, &req.input),
            "jiff_ts" => parse_jiff_ts(req.id, &req.input),
            "jiff_zoned" => parse_jiff_zoned(req.id, &req.input),
            _ => panic!("Unknown mode: {}", mode),
        };
        serde_json::to_writer(&mut out, &resp).unwrap();
        out.write_all(b"\n").unwrap();
    }
    out.flush().unwrap();
}
