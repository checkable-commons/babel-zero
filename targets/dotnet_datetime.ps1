param(
    [ValidateSet('dto', 'stj', 'xml')]
    [string]$Mode = 'dto',
    [switch]$Meta
)

$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$fw = [System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription

if ($Meta) {
    $m = switch ($Mode) {
        'dto' {
            @{
                engine_id = 'dotnet_datetimeoffset'
                name = '.NET DateTimeOffset.Parse'
                ecosystem = '.NET / C#'
                version = $fw
                api = 'DateTimeOffset.Parse(s, InvariantCulture, RoundtripKind)'
                claimed_specs = @('iso8601_subset', 'dotnet')
                supports_rfc9557 = $false
                notes = '.NET BCL DateTimeOffset parser (100ns tick precision; ±14:00 offset cap).'
            }
        }
        'stj' {
            @{
                engine_id = 'dotnet_stj'
                name = '.NET System.Text.Json'
                ecosystem = '.NET / C#'
                version = $fw
                api = 'JsonSerializer.Deserialize<DateTimeOffset>(jsonString)'
                claimed_specs = @('iso8601_1_2019', 'rfc3339_subset')
                supports_rfc9557 = $false
                notes = 'ASP.NET Core default JSON DateTimeOffset parser (strict ISO 8601-1 extended profile).'
            }
        }
        'xml' {
            @{
                engine_id = 'dotnet_xmlconvert'
                name = '.NET XmlConvert.ToDateTimeOffset'
                ecosystem = '.NET / C#'
                version = $fw
                api = 'XmlConvert.ToDateTimeOffset(s)'
                claimed_specs = @('xsd_datetime', 'iso8601_subset')
                supports_rfc9557 = $false
                notes = '.NET XML Schema (XSD 1.0/1.1) dateTime parser.'
            }
        }
    }
    $m | ConvertTo-Json -Compress
    exit 0
}

$epochTicks = ([DateTimeOffset]::new(1970, 1, 1, 0, 0, 0, [TimeSpan]::Zero)).UtcTicks

function Format-DtoResult([DateTimeOffset]$dto, [string]$rawInput) {
    $utc = $dto.ToUniversalTime()
    $deltaTicks = [int64]($dto.UtcTicks - $epochTicks)
    # 1 .NET tick = 100 nanoseconds; use BigInteger for lossless string
    $epochNs = ([System.Numerics.BigInteger]$deltaTicks) * ([System.Numerics.BigInteger]100)
    $subTicks = $utc.Ticks % 10000000
    $subNs = ($subTicks * 100).ToString('D9')
    $utcYmd = $utc.ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
    $localYmd = $dto.ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
    $utcIso = "{0}T{1}.{2}Z" -f $utcYmd, $utc.ToString('HH:mm:ss', [Globalization.CultureInfo]::InvariantCulture), $subNs
    $offSec = [int]$dto.Offset.TotalSeconds
    $offKind = if ($offSec -eq 0 -and ($rawInput.EndsWith('Z') -or $rawInput.EndsWith('z'))) {
        'utc_z_normalized'
    } elseif ($offSec -eq 0 -and $rawInput.Contains('-00:00')) {
        'normalized_to_utc'
    } else {
        'explicit'
    }
    return [ordered]@{
        status = 'ok'
        epoch_ns = $epochNs.ToString()
        utc_iso = $utcIso
        local_ymd = $localYmd
        utc_ymd = $utcYmd
        offset_seconds = $offSec
        offset_kind = $offKind
        tz_annotation = $null
        raw = $dto.ToString('O', [Globalization.CultureInfo]::InvariantCulture)
        error = $null
    }
}

while ($null -ne ($line = [Console]::In.ReadLine())) {
    $trimmed = $line.TrimStart([char]0xFEFF).Trim()
    if (-not $trimmed) { continue }
    $doc = [System.Text.Json.JsonDocument]::Parse($trimmed)
    $reqId = $doc.RootElement.GetProperty('id').GetString()
    $s = $doc.RootElement.GetProperty('input').GetString()
    $doc.Dispose()
    try {
        [DateTimeOffset]$dto = switch ($Mode) {
            'dto' {
                [DateTimeOffset]::Parse(
                    $s,
                    [Globalization.CultureInfo]::InvariantCulture,
                    [Globalization.DateTimeStyles]::RoundtripKind
                )
            }
            'stj' {
                $jsonStr = [System.Text.Json.JsonEncodedText]::Encode($s).ToString()
                $jsonLiteral = '"' + $jsonStr + '"'
                [System.Text.Json.JsonSerializer]::Deserialize[DateTimeOffset]($jsonLiteral)
            }
            'xml' {
                [System.Xml.XmlConvert]::ToDateTimeOffset($s)
            }
        }
        $res = Format-DtoResult -dto $dto -rawInput $s
    } catch {
        $ex = $_.Exception
        if ($null -ne $ex.InnerException) { $ex = $ex.InnerException }
        $res = [ordered]@{
            status = 'err'
            epoch_ns = $null
            utc_iso = $null
            local_ymd = $null
            utc_ymd = $null
            offset_seconds = $null
            offset_kind = $null
            tz_annotation = $null
            raw = $null
            error = "$($ex.GetType().Name): $($ex.Message)"
        }
    }
    $res['id'] = $reqId
    [Console]::Out.WriteLine(($res | ConvertTo-Json -Compress))
}
