# Back up ROVD_2026 and restore it locally

This guide downloads bucket `ROVD_2026` from `https://logger.ldtravocean.com`, then restores it into a new bucket on your Windows InfluxDB at `http://localhost:8086`.

Your installed programs:

- Server: `C:\InfluxDB\influxd.exe` (InfluxDB 2.7.11)
- Command-line client: `C:\InfluxCLI\influx.exe`

You need the remote organization name, your local organization name, and API tokens authorized for backup and restore on the respective servers. A bucket-only read/write token may not be sufficient. Enter tokens at the masked prompts below; do not put them into this document.

## 1. Download a backup

Open a normal PowerShell window. Keep this window open through steps 1–3 so the variables remain available. Connect to the VPN if required to reach the logger server.

Copy and run this block. At the organization prompt, enter the organization that contains `ROVD_2026` on the remote server. The older ROVD backup used `Machine`; verify the organization for this bucket.

```powershell
$influxExe = 'C:\InfluxCLI\influx.exe'
$sourceOrg = Read-Host 'Remote organization containing ROVD_2026'
$backupDir = Join-Path $env:USERPROFILE ('InfluxBackups\ROVD_2026_' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'))
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

$env:INFLUX_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Remote API token' -AsSecureString)).Password
try {
    & $influxExe backup --host 'https://logger.ldtravocean.com' --org $sourceOrg --bucket 'ROVD_2026' $backupDir
    if ($LASTEXITCODE -ne 0) { throw 'Backup failed. Resolve the error before restoring.' }
} finally {
    Remove-Item Env:INFLUX_TOKEN -ErrorAction SilentlyContinue
}

Write-Host "Backup folder: $backupDir"
Get-ChildItem -LiteralPath $backupDir
```

Wait until the command finishes successfully. The folder should contain a `.manifest` file and backup archives. Keep the entire folder together. Record the printed path; it will be under `C:\Users\Zdravko\InfluxBackups`.

## 2. Start your local InfluxDB

If it is already running, skip this step. Otherwise, open a **second PowerShell window** and run:

```powershell
cd C:\InfluxDB
.\influxd.exe
```

Leave this server window open. Visit [http://localhost:8086](http://localhost:8086), sign in, and check your local organization name.

## 3. Restore into a new local bucket

Return to the **first PowerShell window**. Run:

```powershell
$localOrg = Read-Host 'Local organization name'
$newBucket = 'ROVD_2026_LOCAL_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:INFLUX_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Local API token' -AsSecureString)).Password
try {
    & $influxExe restore --host 'http://localhost:8086' --org $sourceOrg --bucket 'ROVD_2026' --new-org $localOrg --new-bucket $newBucket $backupDir
    if ($LASTEXITCODE -ne 0) { throw 'Restore failed. Check the error output.' }
    Write-Host "Restored bucket: $newBucket"
} finally {
    Remove-Item Env:INFLUX_TOKEN -ErrorAction SilentlyContinue
}
```

The remote token is used for downloading; the local token is used for restoring. The timestamp gives each restored bucket a new name. InfluxDB cannot restore into an existing bucket.

If you closed the first PowerShell window, set `$influxExe`, `$sourceOrg`, and `$backupDir` again before restoring. Use the exact backup folder path from step 1.

## 4. Check the restored data

In [local InfluxDB](http://localhost:8086), select your local organization, open **Data Explorer**, and select the bucket name printed by the restore command. Choose a time range covering the backed-up measurements; the default recent time range may show no older data.

If you receive `401` or `403`, check the token and its permissions for the server involved. If localhost refuses the connection, check that the server window from step 2 is still running.

## 5. Find database changes recorded in July

1. Open [local InfluxDB](http://localhost:8086) and go to **Data Explorer**.
2. Select the relevant restored bucket.
3. Under **Measurement**, select **Management**.
4. Switch the results view to **Table**.
5. Open the time-range selector and choose **Custom**.
6. Set the start to **1 July 2026, 00:00** and the end to **1 August 2026, 00:00** to cover the whole of July. Check the timezone displayed by the date selector when entering these times.
7. Apply the range, run the query, and review the records. The **Value** field contains the address associated with each change.

## 6. Development task: application for dive and console-event analysis

**Status: Planned — not implemented.**

Implement an application that runs read-only queries against InfluxDB and summarizes the recorded ROV activity. Start with the locally restored ROVD data, with selectable server, organization, bucket and time range, including an option to analyze all available history.

### Required information

- Total number of dives and number of deep dives.
- Start time, end time, duration and maximum depth for each dive, where the recorded data supports these values.
- Number of console breaks during deep dives, both overall and per dive.
- Time and duration of each console break, where start/end signals are available.
- Total dive time and total time spent in console breaks during deep dives.
- Available data period and any missing or incomplete records affecting the results.

### Implementation steps

1. Inspect the available measurements, fields and tags to identify depth, dive/session state, console status and relevant events.
2. Confirm the definitions of a dive, a deep dive and a console break before implementing the counting rules. Determine whether “deep dive” refers to a depth threshold, the DeepDive scenario, or another recorded state. Define how to handle repeated status samples, brief interruptions and incomplete dives.
3. Implement reusable queries and event grouping. Count distinct dives and breaks, not every sample reporting the same state. Associate each break with its dive and define how events crossing the selected time-range boundaries are reported.
4. Provide a summary view and a per-dive table. Allow opening a dive to inspect its console breaks and the underlying timestamps/records, with a clearly displayed timezone.
5. Add CSV export of the summary and detailed results.
6. Validate the calculations against manually reviewed dives, including a dive without breaks, a dive with multiple breaks, and incomplete or missing data. Mark unavailable results explicitly rather than reporting them as zero.

**Completion criteria:** selecting a bucket and period produces traceable dive and console-break statistics that agree with the manually checked examples. Analysis must not change the recorded data.

Command syntax was checked against your installed CLI. No backup or restore was executed while preparing this guide.

References: [InfluxDB backup](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/backup/) · [InfluxDB restore](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/)
