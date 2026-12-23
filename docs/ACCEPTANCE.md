# Acceptance reports

Functional results from the specification team's tests of the 3.0 builds —
observed behaviour against expected, never code. The implementation team
fixes what is listed under **To fix**, and marks each item `**Fixed in <sha>.**`.

## Upgrade test U — 2026-09-28, build `clean/lan-integration` @ `5c0b6f8`

**Method.** A scratch Home Assistant 2026.9.3 was seeded with a copy of a
real 2.x install's storage — the config entry (a cloud account with LAN Mode
on, `lan_host` in `options`), its 132 registry entities (3 disabled by the
integration), its two devices (Kobra S1 and one ACE Pro), the filament and
capability stores and the restore-state records. The 3.0 build was dropped
in over it and run for 75 s against the real printer over LAN. Every
entity's state was compared with the live 2.x install reading the same
printer at the same moment.

**Passed.**

- The config entry loads on LAN. Its `data`, `options` and version are left untouched.
- All 132 unique ids re-attach, and no entity id changes. 3.0 creates no new entities.
- Both device identifiers are kept (`<user id>-<printer id>` and `…-ace0`). So are the device names, models and firmware version.
- Of the entities provided on LAN, 97 match 2.x exactly in value and unit. All differences are listed below.
- 16 entities are not provided, all of them cloud-only as BEHAVIOUR.md says: MQTT connection entities, file lists and their buttons, the cloud camera, job preview, Z thickness, lifetime totals and ACE firmware.
- The 3 entities disabled in 2.x stay disabled.
- Filament ledger: no job is charged again, and totals, slots and job records are unchanged. One reel's memory
  (`spools["PLA|#5B618F|HPL17-106"]`) moved from 156.7 g to 156.89 g, the
  value its loaded slot already held. 2.x had let the two drift apart, and
  3.0 re-syncs them. **Accepted.**
- `external_spool_loaded` is unavailable where 2.x says `off`. The printer has no
  external holder, so this is BEHAVIOUR G15's specified fix. **Accepted.**

**To fix.**

| # | Observed | Expected |
|---|---|---|
| U1 | `job_current_layer`, `job_total_layers` (and `job_bottom_layers`) have the unit `layers`. | `Layers`. COMPAT.md named a constant instead of giving the text; it now gives the literal string. |
| U2 | `number` states read `360`, `45`, `0`. | `360.0`, `45.0`, `0.0`: float values, as 2.x reported (COMPAT §3 "State formats"). Covers drying duration and temperature, fan speeds, box fan level and every other number. |
| U3 | At setup Home Assistant 2026.9 logs: *Detected that custom integration 'anycubic_cloud' calls `device_registry.async_get_or_create` with a deprecated `via_device` parameter; use `via_device_id` instead* (`entity.py`, line 151). | No deprecation warnings. |
| U4 | At shutdown Home Assistant logs: *Task … name='anycubic_cloud push <title> anycubic_cloud <entry id>' coro=AnycubicCoordinator._async_push_listeners() … was still running after final writes shutdown stage; Integrations should cancel non-critical tasks when receiving the stop event*. | The push task ends cleanly on unload and on Home Assistant stop. |

U1: **Fixed in 894f7ed.**

U2: **Fixed in 4335f21.**

U3: **Fixed in 70049e6.**

U4: **Fixed in ebe11ea.**

### Re-run on `clean/lan-integration` @ `60d851a` (after round 2)

The method is unchanged. Everything under **Passed** above still holds. 104 provided entities now
match 2.x exactly (97 before). The request-file-list buttons now exist on LAN
and read unavailable, which is answer F3 applied as specified. **Accepted.**

- U1, U2 and U3 are still open. This build predates the report.
- U4 did not reproduce in this run: the push task ended before shutdown. Keep the fix anyway. The warning appears whenever a report is still being coalesced when Home Assistant stops.

### Commands on hardware, `60d851a`

These were run from the 3.0 build through Home Assistant against the real printer, with the live 2.x
install reading the same printer as a witness. Only harmless controls were used. Light off, then on; part fan to
20 %, then back to 0 %. Every call returned 200, and 3.0 and the 2.x witness both saw each change within 8 s. **Passed.**

### Attributes, `60d851a`

Every attribute of every entity was compared with live 2.x. These differences are **accepted**:

- `consumables_percent` and `icon_type` in the ACE slot lists are empty on LAN. LAN reports don't carry them, and 2.x showed a made-up `0`.
- `box_info.feed_status` is empty. The last report carried `null`; 2.x kept a stale feed result.
- `box_info.loaded_slot` reads 1. It now agrees with the `ace_loaded_slot` sensor, where 2.x's attribute said null while the sensor said 1.
- `current_status`: `job_download_progress` and `total_print_time_*` are empty on LAN. They come from the cloud; 2.x showed zeros.
- `job_speed_mode` `available_modes` is `[]` on LAN, as BEHAVIOUR states.
- `job_cost` and `last_job_cost` have no `measurement` state class, as COMPAT lists. Home Assistant rejects `measurement` for monetary sensors. Upgraders will see a one-off "no longer has a state class" note in the statistics tools. That goes in the release notes.
- `spool_inventory_remaining`: one reel reads 0.2 g lower. This is the reel-memory re-sync accepted above.

**To fix.**

| # | Observed | Expected |
|---|---|---|
| U5 | On LAN, the printer firmware update entity sets `latest_version` to the installed version, so it claims "up to date". | BEHAVIOUR G10: `installed_version` comes from LAN `info.version` (done), and `latest_version` stays **unknown** until the cloud supplies a target. Never copy the installed version into it. |

U5: **Fixed in 20aa31f.**

## Frontend with the integration — 2026-09-28, `clean/frontend` @ `6a8c382` + `clean/lan-integration` @ `60d851a`

**Method.** The Phase C bundles were built with `npm ci && npm run build` and
served through the integration's `www/` fallback. They were loaded in the scratch
Home Assistant over the 2.x snapshot and the live printer, and rendered in WebKit at 1440 px
and 390 px wide. The panel was opened at `/anycubic_cloud`, and the card on a
dashboard twice: once with the defaults, once with `alwaysShow`, `vertical`,
`round: false`, `use_24hr` and a custom `monitoredStats` list.

**Passed.**

- The panel registers as "Anycubic Cloud & LAN", and every tab loads. The Overview shows the
  printer illustration with the ACE's four spools in their real colours and slot 1 marked loaded. It also shows live state and
  temperatures, the machine and colour-box boxes, move controls and the
  "card ideas" examples.
- The card with default options is folded to its header while the printer is idle, which is the `alwaysShow: false` behaviour.
  With `alwaysShow` it shows the illustration and every requested stat, with live values.
- There were no console errors or page errors at either width.
- The phone layout keeps its width; the page tabs scroll.

**Notes.**

- The Overview's "Firmware update: Current" comes from U5 and will read unknown once U5 is fixed.
- The speed stat reads `2`: the mode code. On LAN, 2.x shows the same, because the names come from the cloud (BEHAVIOUR). **Accepted.**

## Round 3 re-test — 2026-09-28, `clean/lan-integration` @ `4939244` + `clean/frontend` @ `6a8c382`

The full run was repeated: the upgrade test over the 2.x snapshot, the hardware commands and the frontend screenshots.

- **U1–U5 are confirmed fixed on hardware.** The layer unit reads `Layers` and numbers read `45.0`.
  Home Assistant logs **no** warnings from the integration at setup, while running or at shutdown.
  The LAN firmware entity reads `unknown`, and the panel shows the installed version without claiming "Current".
- 110 entities provided on LAN now match 2.x exactly. Every remaining difference is one accepted above.
  The file-list buttons (F3), `external_spool_loaded` (G15), the firmware entity (G10) and the reel-memory re-sync.
- The config entry, all 132 ids, both devices and the ledger are intact. The commands and the frontend pass as before.

**Result: Phase B (LAN) and Phase C (frontend) are accepted.**

## After merging B and C — 2026-09-28, `main` @ `6a353fe`

| # | Observed | Expected |
|---|---|---|
| M1 | The Tests workflow's `ruff check .` now also covers `frontend/python/tests/test_package.py`, and fails there with 12 errors: I001 (import order) and PT009 (unittest-style `assertEqual`/`assertTrue`). Mypy, both pytest jobs and the Frontend workflow pass. | `main` is green. Bring `frontend/python/tests` in line with the repository's ruff rules. Don't exclude it. |

M1: **Fixed in dee3e61.**

## Cloud half — 2026-09-28, `clean/cloud` @ `a60314f` (PR #4) with `anycubic-cloud-client` v0.1.0

**Method.** The upgrade test over a fresh snapshot of the live 2.x install, with the printer now on the cloud (LAN Mode off). It was run twice:
the entry as it is, with its LAN option on (hybrid, where LAN is unreachable and the entry falls back to the cloud), and with the LAN option off (pure cloud). The
test HA reused the live install's saved tokens, so no second token exchange was needed. The run also included a fresh cloud setup through the real
config flow in an empty Home Assistant, the hardware commands, and the panel and card in WebKit.

**Passed.**

- Both variants: the entry loads, and its data, options and version are untouched. All 132 unique ids re-attach with no id changes and no new entities.
  **All 132 are provided**, cloud-only ones included (the file lists, the MQTT entities, the cloud camera, the job preview, the lifetime totals and ACE firmware).
- **127 of 129 compared entities match live 2.x exactly in value and unit.** The two differences are `job_preview`, where 3.0 has the image
  and 2.x reads `unknown` (accepted, an improvement), and X1 below. Attributes are identical apart from differences already accepted: `loaded_slot`,
  `job_download_progress` empty while idle, and the monetary `state_class`.
- Devices are kept. On the cloud the ACE device also gains its firmware version (`1.3.863`), where 2.x left it blank.
- Hardware commands over the cloud: the light and the part fan are both reported back.
- **A fresh cloud setup through the config flow**: menu → token (signs in within 1.2 s) → printer (lists the Kobra S1) → entry. The entry has
  2.x's data keys, unique id = user id, mode 3, and a token store and ledger are written. All 132 entity keys are registered, and the log is free of warnings.
- The panel with cloud data shows the last job at 100 % with its preview image, "Done at Sat 21:32" (F6), and firmware and colour-box updates as "Current".
- The Home Assistant log has no warnings from the integration.

**To fix.**

| # | Observed | Expected |
|---|---|---|
| X1 | `job_filament_used` reads `65.0`. | `65`, the whole number of millimetres, as 2.x reports it (COMPAT §3 'State formats'). |
| X2 | Over the cloud every ACE reel in the card and panel art is drawn **empty**. `consumables_percent` is 0 for every slot, as BEHAVIOUR says it always is. | Fill each reel from the slot's `ace_slot_N_filament_remaining_percent` (`secondary_…` for ACE 2). Unknown = full. Never use `consumables_percent` (FRONTEND.md corrected; DECISIONS 'Reel fill'). |
| X3 | The cloud camera doesn't stream. HA shows *"Could not open the Anycubic cloud camera: The camera channel is encrypted: pass the Agora SDK public key"*. | This is fixed in the library (its ACCEPTANCE L3: the key becomes its default). Once the library is updated, the integration needs no key handling of its own. Re-test the stream after that. |

X1: **Fixed in 30bd535.**

X2: **Fixed in 4058653.**

### Final re-test — 2026-09-28, `clean/cloud` @ `3ed37dd` with `anycubic-cloud-client` `main` @ `ea1b7e1`

- **X1 confirmed.** `job_filament_used` matches 2.x (`65`). 128 of 129 compared entities now match live 2.x exactly. The only
  difference left is `job_preview`, where 3.0 shows the image (accepted).
- **X2 confirmed.** The ACE reels in the art show the slot colours and are sized by the ledger's remaining percentages (84 %, 72 %,
  91 %, 100 %). The printed part on the bed is drawn in the loaded colour.
- **X3 confirmed.** The cloud camera streams live through Home Assistant's WebRTC, on desktop and phone.
- Hardware commands over the cloud (light, part fan) are reported back. The log has no warnings from the integration. The live 2.x
  install stayed healthy throughout.
- Similarity is unchanged (the data tables and import blocks). The secret scan found no hits in 63 files.

**Result: Phase E2 (cloud half) accepted. `anycubic_cloud` 3.0 works over the cloud and over LAN.**

## Beta 2 — field reports from 2.x users, 2026-10-13 (D1–D8)

**Source.** Reports from users on other printers (Kobra X, Kobra 4, Kobra S1 with two ACE Pro units), confirmed where possible on the
development S1. They are stated as what the printer sends and what a user should see. Each one is an acceptance check for 3.0.0-beta.2:
if 3.0 already behaves as expected, add a test that shows it and say so under the item.

### D1. ACE Pro drying limit
- An ACE with `model_id` **40001** (ACE Pro) refuses a dry cycle above **55 °C**, with code **11505** ("The drying request did not enter the target temperature"). Seen on a user's two units; the development S1's ACE Pro reports 40001 too.
- Expected: a drying start on a 40001 unit never asks for more than 55 °C. This covers a material default (e.g. PETG at 65 °C), a value the user set and a preset. The number entity's state reflects the cap. Other model ids are sent what was asked.

**Fixed in hass-anycubic-next@18f855d.** Tests `test_beta2.py::test_d1_*`.

### D2. A refused drying start is visible
- On refusal the printer answers the `setDry` order with a non-success reply carrying a fault code (11505 in the case above), either on the envelope or inside `data`.
- Expected: a WARNING log line naming the code and its description, and the code reaches the last-error sensors. The button must not look as if it worked.

**Fixed in anycubic-lan@533233f, anycubic-cloud-client@b0dabff and hass-anycubic-next@18f855d.** Tests `test_beta2.py::test_d2_*`.

### D3. Second ACE after restart
- After an HA restart, the second ACE's entities on an S1 with 2× ACE Pro stayed unavailable until "Refresh ACE Spools" was pressed.
- Expected: once a push connection (cloud MQTT or LAN) is up, the integration sends the same box-report request as that button, once per connection. It does not open a connection just to send it.

**Already holds over LAN — test `anycubic-lan` `test_client.py::test_box_report_requested_once_per_connection` (anycubic-lan@898ad70).** **Fixed over the cloud MQTT in hass-anycubic-next@18f855d.** Tests `test_beta2.py::test_d3_*`; `test_d3_never_opens_or_holds_the_cloud_link` shows the request neither opens nor holds the link.

### D4. Active channel on the Kobra X
- A Kobra X (machine type 20030) reports filament changes as `print` / `update` / `updated` messages whose data is just `{"channel_no": N, "settings": {"light": 0}}`. It stops updating the ACE's own `loaded_slot` after the first few changes of a print.
- `channel_no` counts from **1** across every box in order. Observed values were 3 and 4 on a 4-slot Kobra X. The base is inferred and has not yet been confirmed against the printer's screen.
- Expected: the loaded-slot sensor follows `channel_no`.

**Fixed in anycubic-lan@533233f, anycubic-cloud-client@b0dabff and hass-anycubic-next@18f855d.** The numbering is `model.ace_slot_for_channel`, marked as an assumption. Tests `test_beta2.py::test_d4_*`.

### D5. Progress-only print updates
- The Kobra X sends `print` / `update` / `updated` with `curr_layer, file_root_path, filename, filetype, print_time, progress, remain_time, settings.light, supplies_usage, total_layers` and **no task id**.
- The S1 adds `display_filename, origin3mf, source_info, temp_gcode`.
- Expected: progress fields apply to the current job, and none of these fields produce a warning-level log line.

**Fixed in anycubic-lan@533233f and anycubic-cloud-client@b0dabff** (no warning was logged before either). Tests `test_beta2.py::test_d5_*`.

### D6. LAN print speed presets
- Over LAN the printer sends no speed-preset list, so the speed select was unavailable through every LAN print. The printer accepts the change locally.
- Codes observed on S1 and Kobra 4: 1 Silent, 2 Standard, 3 Sport.
- Expected: when no list is reported, the select offers those three, and a list the printer does send wins.

**Fixed in hass-anycubic-next@18f855d.** Tests `test_beta2.py::test_d6_*`.

### D7. Kobra 4 camera
- The Kobra 4 (machine type **20028**) FLV endpoint on port 18088 answers `206 Partial Content` like the Kobra X, so go2rtc refuses it.
- Expected: same handling as the Kobra X.

**Fixed in hass-anycubic-next@3b475f3.** Tests `test_camera.py::test_kobra_x_relay[20028]`, `test_beta2.py::test_d7_kobra_4_stream_is_relayed`.


### D8. A finished LAN job reads finished
- Over LAN, when a print ends the printer stops reporting the job (`project` goes null), and job state went straight to `idle`. Over the cloud it reads `finished` until the next job, because the account keeps the last job.
- The printer's info report still carries the ended job in `last_project`, with `state` (`finished`, or `stoped` for a cancelled one), `task_id` and `filename`.
- Expected: over LAN, job state reads `finished` (or `cancelled`) after a job ends, until the next job starts, matching the cloud. `idle` is for a printer that hasn't run a job since setup.

**Fixed in hass-anycubic-next@18f855d.** Tests `test_beta2.py::test_d8_*`. A cancelled LAN job reads `cancelled` as stated here; the cloud's status 3 still reads `failed` (BEHAVIOUR §1.3), unchanged.

### Beta 2 acceptance — 2026-10-13, `clean/beta2` @ `60e7101` with `anycubic-lan` @ `bd516c7` and `anycubic-cloud-client` @ `4cdc23d`

**Method.** The upgrade test over a fresh snapshot of the live install (now 3.0.0b1), against the real Kobra S1 on the cloud (LAN Mode off),
with `--actuate`. Similarity against the excluded trees for all three PRs, and the secret scan.

- The entry loads. Its data, options and version are untouched. All 132 unique ids re-attach, with no id changes and no new entities. Devices are kept.
- **128 of 129 compared entities match live exactly in value and unit.** The one difference is `job_preview`'s timestamp (the same image, fetched later).
- The filament ledger is identical. The light (off/on) and the part fan (20 %, then 0) are reported back over the cloud. There are no warnings from the integration.
- Similarity is unchanged from the last checks: integration 40/12/7 (the data tables and import blocks), cloud client 25/23 (Agora join fields and function-id
  names, as before), `anycubic-lan` 6. The secret scan found 0 hits in 148 files.
- **Not verifiable on the development machine:** D3 for a second unit (one ACE here), D4's numbering (no Kobra X), D7 (no Kobra 4),
  and D1/D2 against the ACE itself (not started a real dry cycle). These rest on their tests until users confirm them.

**Result: Beta 2 accepted.** The libraries were released as `anycubic-lan` 0.1.1 and `anycubic-cloud-client` 0.1.1, and are pinned here.

## Beta 3 — field reports, 2026-10-15 to 2026-10-19 (D9–D20)

**Source.** Reports from users on a Kobra X with and without an ACE 2 Pro, and a Kobra 4 with an ACE 2 Pro in LAN Mode (some of it observed on
3.0.0-beta.2 itself), confirmed where possible on the development S1. They are stated as what the printer sends and what a user should see,
and are the acceptance checks for 3.0.0-beta.3. If 3.0 already behaves as expected, add a test that shows it and say so under the item.

**D9 (diagnostics carry a sign-in token) and D16 (a Kobra 4 charges no LAN print) block the beta.** D17 is wanted but not blocking: if it
doesn't fit safely, say so under it and leave it for a later beta.

### D9. Diagnostics must carry no credential or personal data 🔴
- Confirmed on the live 3.0.0b2 install: the diagnostics download's `cloud.account` block contains **`casdoor_user_token`**. That's a JWT sign-in token for the Anycubic account. Its claims include `email`, `phone`, `id`, `scope` and `exp`, and the one checked had more than two months left. The same block also contains **`tourist_device_id`**.
- The account record also carries `user_activation_key` and `user_url`. A real 2.x download showed that cloud printer and project records carry: the printer serial, hex-encoded, as `description`; every print's file name (`name`, `task_name`, `filename`, `display_filename`, `gcode_name`, `temp_gcode`); and its image (`img`, `image_id`).
- Expected:
  - None of those values appear in a download.
  - A credential added later under a new key mustn't leak either. Any key containing `token`, `secret` or `password`, and any string shaped like a JWT (three base64url segments starting `eyJ`), is redacted wherever it appears.
  - Empty or null values may stay visible.
  - Print history may remain without names or images, because status is what bugs are debugged from.
  - A printer id appears as the same placeholder in every block.
- Test with fixtures carrying each field above. Assert the raw values are absent from `json.dumps` of the download.

**Fixed in hass-anycubic-next@ca9a82f.** Diagnostics use the rules in `redact.py` (shared with D14). Each printer id reads as
`printer_1`, … in every block; the job history keeps its figures under numbered keys. Tests `test_beta3.py::test_d9_*`.

### D10. Filament-change steps, counted per box (corrects D4)
- During a multi-colour print, a Kobra X (20030) with an ACE 2 Pro sends `print` messages with `action: start`, `code: 200`, and these states:
  - `extfilbox_filament_feeding`, `extfilbox_filament_unfeeding`: data `{"channel_no": N, "taskid": …}`. **No `unit_no`.** This is the printer's own feeder.
  - `ace_filament_feeding`: data `{"channel_no": N, "taskid": …, "unit_no": 1}`. This is the ACE.
  - `nozzle_purging`: data `{"channel_no": N, "taskid": …}`.
- Observed sequence in one print: own feeder 1 → 1 → 2, then ACE unit 1 channel 1, then ACE unit 1 channel 2.
- **`channel_no` counts from 1 within its box, not across boxes.** D4's "across every box in order" was wrong.
- Not yet known: which entry in the box list is the Kobra X's own feeder when an ACE is fitted, and whether `unit_no` 1 means list index 0 or 1. The ACE 2 Pro's drying report names box `id: 0`. Without an ACE, the Kobra X's own feeder is the only box (#34).
- Expected:
  - A feed with one box sets that box's loaded slot to `channel_no − 1`.
  - On a printer whose boxes are all ACEs (e.g. an S1 with two), `unit_no` U selects ACE U.
  - On a Kobra X with an ACE, the loaded slot isn't changed until the mapping is confirmed. A wrong slot is worse than a stale one.
  - Purge and unfeed steps change nothing and log nothing above debug.

**Fixed in anycubic-lan@375bdaa, anycubic-cloud-client@fb63060 and hass-anycubic-next@e391fc2.** The libraries parse the steps
(`FilamentFeed` / `PrintUpdate.filament_step`, `unit_no`); purge and unfeed steps change nothing and are never job states. The box
mapping is in one place, `model.box_and_slot_for_feed`: one box takes any feed (`channel_no − 1`); on a Kobra X with an ACE (more than
one box, or an ACE has reported feeding) the loaded slot is left unchanged; otherwise `unit_no` U selects the U-th ACE. Beta 2's
numbering across boxes is gone. Tests `test_beta3.py::test_d10_*`, `anycubic-lan` `test_beta3.py`, `anycubic-cloud-client` `test_beta3.py`.

### D11. ACE 2 Pro drying report without a temperature
- The ACE 2 Pro's periodic `multiColorBox` / `autoUpdateDryStatus` / `success` report carries per box only `{"id": 0, "drying_status": {"duration": 14400, "humidity": 28, "remain_time": 162, "status": 1, "target_temp": 50}}`. There's **no `temp`**.
- Expected: drying state, humidity, target and remaining time update from it. The box temperature keeps its last reading and is never set to 0 or unknown because of this report. Nothing is logged above debug.

**Fixed in anycubic-lan@375bdaa and hass-anycubic-next@e391fc2.** The temperature already kept its reading (a partial box report is
merged field by field); the humidity inside `drying_status` was not read, and a box given as an object rather than a list was not
taken. Both are now. Tests `test_beta3.py::test_d11_*`, `anycubic-lan` `test_beta3.py::test_drying_report_without_temperature`.

### D12. A cloud refresh must not overwrite the slot the printer reported
- While the printer was printing from slot 4, the loaded-slot sensor changed to slot 2. No message from the printer arrived at that moment. The only event was the periodic cloud printer-info refresh. The cloud record's `multi_color_box[].loaded_slot` goes stale during a print. The Anycubic slicer shows the wrong slot too.
- Expected: once the printer has reported a loaded slot (by MQTT or LAN, through any of D4, D10 or D13), a cloud refresh doesn't change it. The printer's next report does. With no printer report, the cloud value is used. Other fields from the cloud refresh (temperatures, spools) still update.

**Fixed in hass-anycubic-next@e391fc2.** The slot the printer itself reported (a feed, or a box's own `loaded_slot` over LAN or the
cloud MQTT) is kept over a cloud refresh; the printer's next report changes it, and a repeat of a stale box value does not. Tests
`test_beta3.py::test_d12_*`.

### D13. The printer's own `current_filament` report
- The `extfilbox` report with `action: auto`, `state: done` carries `current_filament` as `"<box>-<slot>"`, both counted from 0. `"0-3"` was observed while the screen showed slot 4 and `channel_no` was 4. It reads `""` while the filament is retracted for leveling or wiping.
- Expected: on a printer with one box, the loaded slot follows it. An empty or malformed reading keeps the last slot. With several boxes, apply the same certainty rule as D10.

**Fixed in anycubic-lan@375bdaa, anycubic-cloud-client@fb63060 and hass-anycubic-next@e391fc2.** Over LAN the `auto` report also no
longer replaces the external holder. It goes through the same mapping as D10. Tests `test_beta3.py::test_d13_*`.

### D14. Logs must not carry printer identifiers
- A debug log of an MQTT message printed the raw payload. A `buried` / `PrintStart` report includes `cn_code`, and only the printer key in the topic was redacted.
- Expected: no log line at any level contains `cn_code`, serials, MAC or IP addresses, printer keys, or any value under a key containing `token`, `secret` or `password`. Use the same rules as D9.

**Fixed in hass-anycubic-next@ca9a82f and 5b3f5b8, and anycubic-lan@375bdaa.** `redact.py` holds the rules D9 uses; the LAN
message log, every log line that carries an error's text, and the coordinator's name use them, and the printer's address is no longer in
any log line (the `lan_unreachable` and `lan_connection_lost` messages no longer name it). The cloud MQTT log already held: it logs
kind/action/state and the redacted topic only (`anycubic-cloud-client` `test_beta3.py::test_message_log_has_no_identifiers`).
Tests `test_beta3.py::test_d14_*`.

### D15. Job numbers that arrive as text, and job `-1`
- During a LAN print a Kobra 4 sends the job number as **text**: `task_id: "-1"` in the info report's `project` block, and `taskid: "-1"` in the `print` report sent when the print starts. Every LAN print is `-1`.
- The `last_project` block (the one with a `localtask` field) carries the previous **cloud** job number, also as text (`"131189709"`).
- Expected:
  - A job number that arrives as text is read the same as a number, including a negative one.
  - `-1`, `0` and anything that isn't a whole number identify no job. Two jobs both numbered `-1` are never treated as the same job.

**Fixed in anycubic-lan@375bdaa** (text was read only as digits, so `"-1"` was no number). Text and numbers read the same; `Job.job_id`
names a job only above 0, and the job merge and the ledger use it. The cloud client already read text (`as_int`). Tests
`test_beta3.py::test_d15_*`, `anycubic-lan` `test_beta3.py::test_job_number_as_text_or_number`.

### D16. LAN prints are charged without relying on a job number 🔴
- Observed on beta.2: two identical short LAN prints from slot 4 (about 0.9 g, 309 mm "filament used" each). The spool didn't change, and neither job is in the history. The 309 mm was seen while printing. The charge was skipped only because the job had no number.
- Expected:
  - Every LAN print that Home Assistant watched running is charged to its spool once, when it finishes. That includes the same file printed twice in a row, whose finished record reads identically both times.
  - A print that finished before Home Assistant was watching (an upgrade or a restart) isn't charged.
  - A job is never charged twice, whether it's seen over LAN, over the cloud, or both. A Kobra S1 gives LAN prints a real job number that the cloud may later report.
  - Switching the printer from LAN Mode back to the cloud never charges a job again. Seen on 2.x: the cloud re-reported its newest job (a September print, charged at the time) as soon as the printer came back, and it was charged a second time.

**Fixed in hass-anycubic-next@e033dd3** (with D15). A run is followed per source and charged once when that source shows it over,
whatever its number; only numbered jobs touch `last_job_id`, and a number charged since setup is not charged again. Beta 2 stores load
unchanged (the stored shape is the same). Tests `test_beta3.py::test_d16_*`: two consecutive -1 prints, the same file twice, a print never
watched running, a beta.2 store, LAN to cloud and back, and a numbered job seen on both sources.

### D17. A restart mid-print shouldn't lose the print (wanted, not blocking)
- Today a print is charged once, at the end, and only if it was watched running. A Home Assistant restart mid-print loses the whole job.
- The reporter's own automation counts as the print runs: each time "filament used" rises, the new millimetres are converted to grams for the slot loaded at that moment. That survives restarts and handles multi-colour prints, and the spool goes down live.
- Expected, if adopted: charging is incremental and persisted, the total for a job matches what a charge at the end would give, and nothing is counted twice across a restart.

**Deferred — a LAN print numbered `-1` carries nothing that survives a restart and tells it apart from the next print of the same
file, so a persisted partial charge could be counted twice or lost; and a multi-colour cloud job's split is only known at its end.**
D16's charge at the end stands.

### D18. A "LAN Mode active" sensor
- In cloud mode the Kobra 4 closes all its LAN ports. Whether port 18910 answers tells the current mode reliably. The reporter uses that as a sensor today.
- Expected: a binary sensor that is on while the printer's LAN port answers and off when it's refused. It's never unavailable just because the printer is in cloud mode. Switching modes from Home Assistant isn't possible as far as anyone knows; the printer's messages point to its screen.

**Fixed in hass-anycubic-next@5b3f5b8.** `binary_sensor.<printer>_lan_mode_active` reads the outcome of the coordinator's own
connection attempts (the refresh already runs the handshake while not connected, G2): on once a handshake succeeds, off when the port
refuses (`PrinterUnreachableError`) or the printer answers in cloud mode (`LanModeDisabledError`). No other connection is opened. It exists
only for printers with a LAN Mode address and stays available while the printer is in cloud mode. Tests `test_beta3.py::test_d18_*`.

### D19. Firmware version in LAN Mode
- Observed on beta.2: printer and ACE firmware read `unknown` in LAN Mode. The LAN info report carries the printer's firmware as `version` (`"2.7.2.7"` on a Kobra S1).
- Expected: the printer firmware entity reads the LAN `version` while in LAN Mode. ACE firmware may stay unknown if nothing local reports it.
- Also observed and expected: the cloud camera and the file-list buttons are unavailable in LAN Mode.

**Already holds — test `test_beta3.py::test_d19_lan_firmware_and_cloud_only_entities`.** In LAN Mode the firmware entity's
`installed_version` is the LAN `version`; its state reads unknown because the latest version is unknown over LAN (U5). The cloud camera
and the local and USB file-list buttons are unavailable in LAN Mode.

### D20. The update coordinator is created with its config entry
- Core requires it, so it matters for the core `anycubic` integration too. Expected: every coordinator receives the config entry when it's built.

**Already holds — test `test_beta3.py::test_d20_coordinators_have_their_entry`.** The integration has one coordinator class,
built with `config_entry=` in every case.

### Beta 3 acceptance — 2026-10-19, `clean/beta3` @ `bf4c20f` with `anycubic-lan` @ `1f02367` and `anycubic-cloud-client` @ `dd26db4`

**Method.** The upgrade test over a fresh snapshot of the live install (now 3.0.0b2), against the real Kobra S1 on the cloud (LAN Mode off),
with `--actuate`. Similarity against the excluded trees for all three PRs, and the secret scan.

- The entry loads. Its data, options and version are untouched. All 132 unique ids re-attach, with no id changes. Devices are kept.
- **128 of 129 compared entities match live exactly in value and unit.** The one difference is `job_preview`'s timestamp (the same image, fetched later).
- One new entity, as D18 asks: `binary_sensor.anycubic_kobra_s1_lan_mode_active`, enabled. It reads `off` with the printer in cloud mode, not unavailable.
- 54 entities read unavailable or unknown at idle, the same as beta.2 (buttons without a press, and job values with no job).
- The filament ledger is identical. The light (off/on) and the part fan (20 %, then 0) are reported back over the cloud. The only warning in the log is
  Home Assistant's notice for any custom integration.
- Similarity is unchanged from beta.2: integration 40/12/7 (the error-code table, the density table and import blocks), cloud client 25/23
  (Agora join fields and function-id names), `anycubic-lan` 6. The secret scan found 0 hits in 110 files.
- **Not verifiable on the development machine:** D10, D12 and D13 (no Kobra X), D11 (no ACE 2 Pro), D15 and D16 with a printer that numbers
  LAN prints `-1` (Kobra 4), and D18 in LAN Mode. These rest on their tests until users confirm them.

**Result: Beta 3 accepted.** The libraries were released as `anycubic-lan` 0.1.2 and `anycubic-cloud-client` 0.1.2, and are pinned here.

### Beta 3 on hardware in LAN Mode — 2026-10-19, live install on 3.0.0b3

The development S1 was switched to LAN Mode with the live install running beta.3. One single-material print was started over LAN
(task `-1`) and ran to the end.

- **D18:** `lan_mode_active` went from `off` to `on` within a refresh, with no restart.
- **D19:** the printer firmware entity's installed version is `2.7.2.7` in LAN Mode; its state is unknown, as stated.
- **D8:** job state went `preheating` → `printing` → `finished`, and stayed `finished`.
- **D15/D16:** the job numbered `-1` was charged once to the slot that fed it, 724.2 → 721.2 g (3.0 g of PLA+). The printer reported
  951 mm, which is 2.84 g at PLA's density. "Last job filament" reads 3.0 g. Refreshes after the end charged nothing more.
- **Observed, not specified:** job progress and job filament used read unavailable once the job is `finished` (no running job). Over the
  cloud they keep the last job's values. Not a defect against D8; noted for a later round.
- **D8 (cancelled):** a LAN job stopped during preheating reads `cancelled`; it reported 0 mm and nothing was charged.
- **Observed, not specified:** "Last job filament" changed from 3.0 to 2.8 g when the printer dropped off the network for ~20 s and
  reconnected, with no new job. The spools did not change. The value should not be recomputed on reconnect; noted for a later round.

## Beta 4 — field reports, 2026-10-19 to 2026-10-20 (D21–D23)

**Source.** hass-anycubic #44, from a Kobra S1 Max owner with an ACE, with diagnostics, and the development Kobra S1's own history. 2.x
shipped these in 2.9.9, so they are compatibility facts as well as features: COMPAT.md has the new rows, and an update from 2.9.9 must find
the same unique ids on the same devices. If 3.0 already behaves as expected, add a test that shows it and say so under the item.

### D21. Chamber temperature, where the printer has a sensor
- A Kobra S1 Max reports a real chamber temperature in the printer's temperature data (`curr_chamber_temp`, 32 °C in the reporter's
  diagnostics), both in the cloud record and when asked locally. A Kobra S1 has no chamber sensor and reports `0` in the same field.
- Expected: a `chamber_temperature` sensor on the printer device, °C, device class temperature. It's created the first time the printer reports a
  non-zero value, and never on a printer that only ever reports `0` or nothing. `0` reads as "no reading", not as 0 °C.

**Fixed in anycubic-cloud-client@ac5f868 and hass-anycubic-next@38e703b.** LAN and cloud MQTT already read `curr_chamber_temp`
(anycubic-lan `test_tempature_merges_and_chamber_flag`); the cloud record's `parameter.curr_chamber_temp` was not read
(`PrinterDetail.chamber_temp`, test `test_chamber_temperature_from_the_record`), and there was no entity. Tests in `tests/test_beta4.py`:
`test_d21_lan_chamber_temperature_on_first_non_zero_reading`, `test_d21_lan_printer_reporting_nothing_gets_no_chamber_sensor`,
`test_d21_cloud_chamber_temperature_from_the_record_and_mqtt`, `test_d21_cloud_chamber_temperature_from_mqtt_first`.

### D22. ACE humidity, where the box has a sensor
- An ACE's own report carries `humidity`. Some boxes send real values (58–84 % have been seen); others send `0`. D11's ACE 2 Pro drying report
  carries it too.
- Expected: `ace_humidity` on the first ACE and `secondary_ace_humidity` on the second, %, device class humidity. As with D21, each is created on
  the first non-zero reading, and `0` means no sensor. 3.0 already shows humidity in the card's box data; this is the entity.

**Fixed in anycubic-lan@10fd1a0 and hass-anycubic-next@38e703b.** The cloud record already carried the box's `humidity`
(anycubic-cloud-client `test_ace_humidity_from_the_record`); the LAN parser, which also reads the cloud's pushed box reports, dropped it
(`AceBox.humidity`, tests `test_box_humidity_is_read`, `test_box_humidity_of_two_boxes_and_a_partial_report`), and there was no
entity. A non-zero drying-report humidity (D11) counts too and is preferred, as in the card's box data. Tests in `tests/test_beta4.py`:
`test_d22_lan_ace_humidity_on_first_non_zero_reading`, `test_d22_lan_drying_report_humidity_creates_the_sensor`,
`test_d22_cloud_ace_humidity`, `test_d22_cloud_record_humidity_at_setup`.

### D23. The box fan is the printer's enclosure fan
- On the development Kobra S1 on 2026-10-19, `box_fan_level` went to 60, then 80, during a print (08:10–08:18 UTC) while the ACE never dried. It
  is set through the same print-settings command as the part and auxiliary fans. It belongs to the printer, not the ACE.
- Expected: `box_fan_level` sits on the **printer** device, named "Chamber Fan Level". Its unique id doesn't change, so an existing entity keeps
  its entity id and only changes device. The `set_box_fan_level` number is named "Set chamber fan level". The sensor is created when the
  printer first reports the value, so a printer that never reports it gets no entity. A second ACE doesn't get a copy.

**Fixed in hass-anycubic-next@38e703b.** The sensor sat on the first ACE and was created with it. It is now on the printer, created once
`box_fan_level` is reported; a registry entry 2.x left on the ACE is moved to the printer device at setup, before any reading, with its
entity id unchanged. Tests in `tests/test_beta4.py`: `test_d23_chamber_fan_on_the_printer`, `test_d23_chamber_fan_created_when_first_reported`,
`test_d23_existing_box_fan_moves_to_the_printer`.
- Upgrade check: from a 2.9.9 install, `box_fan_level` re-attaches to the printer device and `chamber_temperature`/`ace_humidity` re-attach
  wherever 2.9.9 had created them.

**Fixed in hass-anycubic-next@38e703b — test `test_2x_cloud_entry_upgrade`** (`tests/test_cloud_upgrade.py`): every COMPAT §3.1 row,
the three new ones included, is seeded as 2.x stores it, with `box_fan_level` on the ACE device; after setup `box_fan_level` is on the
printer device under the same entity id, and `chamber_temperature` and `ace_humidity` are provided with values (the box fan waits for its
first report, which over the cloud only a pushed `fan` message carries).

### D24. A finished print is charged to the slot that fed it 🔴
- **Source.** hass-anycubic #40, 2026-10-21: beta.3 on a Kobra 4 + ACE 2 Pro in LAN Mode, four short single-material LAN prints from
  ACE slot 4 (PETG). Each was charged once, as D16 asks, but **three of the four went to slot 1**.
- Observed: at the end of a print the Kobra 4 retracts the filament and reports its idle loaded slot (slot 1) about 15 s **before** it
  reports `finished`. During those seconds the job still reads printing and "filament used" no longer rises. The one print charged
  correctly was the one where both reports arrived together. The reporter's own automation, which charges as the print runs to the slot
  loaded at that moment, got the right slot every time.
- Expected:
  - A finished print is charged to the slot that was feeding it **while filament was going through**. A slot reported after the last
    rise in "filament used" (the retract) doesn't decide where the print is charged.
  - Where a print without a per-filament breakdown fed from more than one slot, the slot that fed most of it is charged.
  - The slot loaded at the moment the print ends is only used for a print that Home Assistant didn't watch running.
  - What one print fed never decides where the next one is charged.
  - Holds for cloud jobs too, not only LAN jobs numbered `-1`.
- 2.x fixes the same fault in 2.9.10. The behaviour above is the whole requirement.

**Fixed in hass-anycubic-next@eee7378.** The ledger charged a single-material print to the slot loaded *when it ended*, and also stored
any slot seen while the job read printing, the retract included. Now each run books every rise in "filament used" to the slot loaded as
that rise is reported (the ledger runs on every report). The slot that fed the most is charged, so a slot reported after the last rise
decides nothing. The slot loaded at the end is used only when the run was never seen feeding. The remembered `feeding_slot` is dropped when
a run ends, so it can't carry to the next print. LAN and cloud runs are tracked the same way, including cloud jobs with a one-colour
breakdown. Tests in `tests/test_beta4.py`: `test_d24_kobra4_retract_before_finished` (retract before `finished`, and both together),
`test_d24_the_slot_that_fed_most`, `test_d24_slot_at_the_end_only_for_a_print_not_seen_feeding`, `test_d24_one_print_never_decides_the_next`,
`test_d24_lan_print_from_slot_4` (the field report: four LAN prints numbered `-1` from slot 4, each retracting to slot 1 first),
`test_d24_cloud_job`.

### Beta 3 in the field — Kobra 4 + ACE 2 Pro, LAN Mode (hass-anycubic #40, 2026-10-21)

- Updated from beta.2 through HACS: every entity came back with the same id and the spool data carried over. The one new entity is
  `lan_mode_active` (D18). The firmware reads `1.2.1.3` in the update entity's `installed_version` (D19).
- **D15/D16 hold on a printer that numbers LAN prints `-1`:** four LAN prints in a row, the same file twice among them, each charged once.
  The slot was wrong for three of them (D24).
- **LAN → cloud:** nothing was charged again over 9 minutes in cloud mode; the filament store was byte-for-byte unchanged (D16).
- **D18:** `lan_mode_active` went `off` about 5 s after the reporter's own port check and stayed off; the printer stayed online through the cloud.
- LAN printing facts from the same report (paged `listLocal`, plain `.gcode` storage, thumbnails) are in `anycubic-lan` PROTOCOL §7.3.

### D22 in the field — beta.3, Kobra 4 + ACE 2 Pro, LAN Mode (hass-anycubic #40, 2026-10-22)

- Observed on beta.2 and beta.3: the card's box humidity reads `0` in LAN Mode and real values (27–37 %) over the cloud. 2.9.7 showed real
  values in LAN Mode too. Over LAN this box sends its humidity on the box itself (`multi_color_box[].humidity`), not in `drying_status`.
- That is the box-level reading D22 asks for, so beta 4 covers it. The development S1's ACE Pro sends `humidity: 0` over LAN (no
  sensor), so the positive case rests on the D22 tests and on the reporter.
- **Decided 2026-10-22 (Nino): unknown, not 0 → D25 in Beta 5.** Was: the reporter asks for the card's box data to read *unknown* rather than `0` while no
  humidity has been reported. BEHAVIOUR.md documents `humidity` "reads 0 without a sensor", as in 2.x, so this would be a deliberate
  change to the card's data.

### Beta 4 acceptance — 2026-10-22, `clean/beta4` @ `db35c50` with `anycubic-lan` @ `5e0c097` and `anycubic-cloud-client` @ `75e5a62`

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b3, 133 entities), on Home Assistant 2026.10.2, against the
real Kobra S1 **in LAN Mode** (beta 3 was accepted in cloud mode), with `--actuate`. Similarity against the excluded trees for all three
branches, including 2.9.10, which fixes D24 in 2.x. Secret scan.

- The entry loads. Its data, options and version are untouched. No entity id changed or went missing. Both devices are kept.
- **All 130 compared entities match live exactly in value and unit.** No new entity: the S1 has no chamber sensor (D21) and its ACE Pro
  reports humidity `0` (D22), so neither sensor is created, as specified.
- **D23:** `sensor.anycubic_kobra_s1_ace_box_fan_level` ("Chamber Fan Level") and `number.office_anycubic_kobra_s1_set_box_fan_level`
  ("Set chamber fan level") sit on the printer device with their entity ids unchanged.
- The light (off/on) and the part fan (20 %, then 0) are reported back over LAN, matching live. The filament ledger is identical. The only
  warning in the log is Home Assistant's notice for any custom integration.
- 61 entities read unavailable or unknown at idle, against 54 in beta 3's cloud-mode run. The difference is the cloud-only entities in LAN
  Mode (D19), and live beta.3 reads the same.
- Similarity is unchanged: integration 40/12/7 (the error-code table, the density table, import blocks), cloud client 25, `anycubic-lan` 6.
  D24's ledger shares nothing with 2.9.10. The secret scan found 0 hits in 66 files.
- **Not verifiable on the development machine:** D21 and D22 with real sensors, and D24 on a printer that retracts before `finished`. These
  rest on their tests until users confirm them.

**Result: Beta 4 accepted.** Merged: next #11, `anycubic-lan` #4, `anycubic-cloud-client` #5. Library releases and the beta are next.

## Beta 5 — decisions and field reports from 2026-10-22 (D25)

### D25. The ACE's humidity in `box_info` reads unknown, not 0, until there is a real reading
- **Source.** hass-anycubic #40 (Kobra 4 + ACE 2 Pro, LAN Mode): the `box_info` attribute's `humidity` read `0` while nothing had been
  reported. Automations that compare it with a threshold took the box for very dry. Nino decided (2026-10-22) that unknown is right, even
  though 2.x shows `0` there.
- Expected:
  - `box_info.humidity` is **`null`** until the box has reported a non-zero humidity (its own or in a drying report, as D11 and D22
    read them). A box without a sensor, which only ever sends `0`, stays `null`.
  - Once a real value has been reported it is shown, and later partial reports keep it, as they keep everything else in the box.
  - Applies to both ACEs, LAN and cloud alike.
  - The `ace_humidity` / `secondary_ace_humidity` sensors are unchanged (D22). Nothing else in `box_info` changes.
  - The card and panel don't show humidity today; whatever reads `box_info` must cope with `null`.
- This is a deliberate change from 2.x. It goes in the release notes, and COMPAT/BEHAVIOUR say so.

**Fixed in hass-anycubic-next@3ce0bc6.** `box_info.humidity` is now the same reading as the `ace_humidity` / `secondary_ace_humidity`
sensors (drying report, else the box's own) and `null` where they have none; the sensors and the other `box_info` keys are unchanged.
An explicit `0` after a real reading reads `null` again, as the sensor reads unavailable (D22). Integration only; the card and panel read
only `box_info.loaded_slot`, and diagnostics do not include it, so `frontend/` is unchanged. COMPAT lists only the attribute names, so
it needs no note. Tests in `tests/test_beta5.py`: `test_d25_lan_box_that_only_reports_0_reads_null`,
`test_d25_lan_real_reading_is_shown_and_kept_through_partial_reports`, `test_d25_lan_drying_report_reading_counts`,
`test_d25_lan_second_ace`, `test_d25_cloud_box_that_only_reports_0_reads_null`, `test_d25_cloud_real_reading_is_shown_and_kept`,
`test_d25_cloud_second_ace`.

### Beta 5 acceptance — 2026-10-22, `clean/beta5` @ `df61ac4` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.3

**Method.** As for beta 4: the upgrade test over a fresh snapshot of the live install (now 3.0.0b4, 133 entities), Home Assistant
2026.10.2, the real Kobra S1 in LAN Mode, `--actuate`; similarity and the secret scan.

- The entry loads untouched, no entity id changed, both devices kept, no new entity. **All 130 compared entities match live** in value and
  unit. The ledger is identical; the light and part fan respond; the log is clean. 61 unavailable/unknown at idle, as in beta 4.
- **D25 on hardware:** `sensor.anycubic_kobra_s1_ace_spools` → `box_info` reads `"humidity": null` (live beta.4: `0`). The ACE Pro sends
  `0` (no sensor). Every other key is identical to live.
- Similarity unchanged (40/12/7); the secret scan found 0 hits in 42 files.

**Result: Beta 5 accepted.** Merged next #12. No library change.

## Beta 6 — field reports from 2026-10-27 to 2026-11-10 (D26–D32)

Nino asked (2026-11-14) for every open report and request to be done and released. 2.x shipped the same behaviour in 2.9.11; these
items state it as behaviour only.

### D26. A slice-parameter reply is read, not reported as an error
- **Source.** hass-anycubic #48 (Kobra 3, cloud): a cloud MQTT `print` report with `action` `getSliceParam`, `state` `done`, `code` 200
  and `data` `{"ams_settings": {"use_ams": true}, "file_key": "<hex>", "slice_param": {…}, "taskid": "<n>"}` was logged as an error.
  `slice_param` holds `bed_temperature`, `brim_type`, `filament_retract_length`, `filament_type` (seen as `";PLA"`, with a stray `;`),
  `fill_density`, `layer_height`, `paint_infos` (list of `{filament_used, material_type, paint_color [r,g,b], paint_index}`),
  `perimeter_*`, `printer_settings_id`, `remain_time`, `size_x/y/z`, `support_material_auto`, `temperature`, `travel_*`.
- Expected: the reply is accepted silently (no error or warning in the log, at most debug). Its `paint_infos` are used for the running
  job wherever the job's per-material breakdown is used (D29). Unknown keys inside `slice_param` are ignored, never an error.

**Fixed in hass-anycubic-next@f581ab8** with anycubic-cloud-client 0.1.4 (`clean/beta6`). D26 needed no library change: the
library already parsed the reply; the integration now keeps its `paint_infos` (`CloudData.slice_param`, task-checked) and
`Printer.job_paints` uses them when the job record's slice data has none. Tests: library `tests/test_beta6.py::test_slice_param_reply_is_read_quietly`;
integration `test_d26_slice_param_reply_is_quiet`, `test_d26_reply_for_another_task_is_not_this_job`,
`test_d26_the_jobs_own_breakdown_wins`, `test_d26_d29_pushed_breakdown_charges_by_colour`. Open: B6-Q1.

### D27. The cloud camera over Amazon Kinesis Video (second transport) 🔴
- **Source.** hass-anycubic #49: for some accounts the camera-open order returns no `shengwang` block, only
  `data.token` = `{"region": "eu-west-3", "tmpSecretId": "ASIA…", "tmpSecretKey": "…", "sessionToken": "…", "expiration": <int>}`.
  The printer starts pushing all the same (D28). Today that reads as "no camera credentials".
- Anycubic Slicer Next views these with the Kinesis Video Streams WebRTC SDK as a **VIEWER** on the signalling channel whose
  **name is the printer's `key`**, the printer being MASTER. The four token fields are temporary AWS credentials
  (access key id, secret, session token) for that region. This is the public KVS WebRTC protocol:
  1. `POST https://kinesisvideo.<region>.amazonaws.com/describeSignalingChannel` `{"ChannelName": <key>}` → `ChannelInfo.ChannelARN`.
  2. `POST …/getSignalingChannelEndpoint` `{"ChannelARN", "SingleMasterChannelEndpointConfiguration": {"Protocols": ["WSS","HTTPS"],
     "Role": "VIEWER"}}` → the `WSS` `ResourceEndpoint`.
  3. Connect to that endpoint with a SigV4-presigned URL (service `kinesisvideo`, query `X-Amz-ChannelARN` and `X-Amz-ClientId`, only
     `host` signed, session token in the query before signing, `X-Amz-Expires` 299). Both POSTs are SigV4-signed JSON.
  4. Send `{"action": "SDP_OFFER", "messagePayload": base64(JSON {"type": "offer", "sdp": …})}`. The printer replies
     `{"messageType": "SDP_ANSWER", "messagePayload": base64(JSON {"type": "answer", "sdp": …})}` and then trickles
     `ICE_CANDIDATE` messages (payload base64 JSON `{candidate, sdpMid, sdpMLineIndex}`). Send the browser's candidates the same way.
     `STATUS_RESPONSE` with an `errorType` or non-200 `statusCode` is an error; empty frames are keep-alives.
- Expected:
  - When the order returns a `shengwang` block, Agora is used exactly as today, even if `token` is also present (Nino's account gets both).
  - When it returns only a complete `token` block, the cloud camera streams over KVS: Home Assistant brokers signalling only (offer out,
    answer and the printer's candidates back to the browser, browser candidates out); no video passes through Home Assistant.
  - An incomplete `token` block (any of the four missing) counts as no credentials. No re-login retry when a usable block came back.
  - The offer waits for the printer's `pushStarted` (D28) for up to a few seconds, then goes anyway. With no answer it is resent, only
    while no answer at all has come back, a small number of times, then the stream fails with a clear message.
  - `initFailed` / `pushFailed` from the printer fails the stream with that state named. AWS refusing (e.g. expired token) fails with
    AWS's message. Credentials never appear in logs, errors or diagnostics.
  - With neither block, the error says so honestly (it no longer implies a session conflict when credentials did come back).
- Untested on hardware here: Nino's printer is in LAN Mode (off the account). The #49 reporter (@dimennar) offered to test.

**Fixed in hass-anycubic-next@f581ab8** with anycubic-cloud-client 0.1.4 (`clean/beta6`): `sigv4.py` (header and presigned
SigV4) and `kinesis.py` (`KinesisViewerSession`: describe channel, VIEWER endpoint, presigned websocket with `X-Amz-ChannelARN`,
`X-Amz-ClientId`, the token before signing and 299 s, offer after `pushStarted` or 5 s, resent while unanswered up to 3 times, trickle
ICE both ways, `STATUS_RESPONSE` errors, `initFailed`/`pushFailed`, AWS's own message with any credential scrubbed);
`open_camera_stream` returns Agora credentials when a `shengwang` block is present, else `KinesisCredentials` from a complete `token`
block. The integration's `cloud_camera` brokers the signalling (answer and printer candidates to the browser as they arrive).
Tests: library `test_sigv4_*` (AWS's `get-vanilla`, IAM `ListUsers` and S3 presigned examples), `test_presigned_signalling_url`, the
camera-order tests and the fake-websocket flow (`test_full_signalling_flow`, `test_offer_resent_while_unanswered_then_fails`,
`test_printer_failure_fails_the_stream`, `test_status_response_error`, `test_aws_refusal_is_aws_message` and others); integration
`test_d27_*`. Open: B6-Q2, B6-Q3, B6-Q4.

### D28. The printer's video reports are read
- **Source.** #49: cloud MQTT `video` reports, `action` `startCapture`, `state` `initSuccess` → `pushStarted` (code 200), also
  `pushStopped`, `pushFailed`, `initFailed`, `data` null. Logged as an unknown update today.
- Expected: accepted silently; the latest state is kept per printer for D27 and reset when a new camera-open order is sent.

**Fixed in hass-anycubic-next@f581ab8** with anycubic-cloud-client 0.1.4: `video`/`startCapture` reports parse as `VideoUpdate`
(understood, debug-only); the integration keeps `CloudData.video_state`, resets it before each camera order and passes each state to
a running Kinesis session. Tests: library `test_video_reports`, `test_unknown_video_report`; integration `test_d28_video_reports_are_quiet`,
`test_d27_token_only_streams_over_kinesis`.

### D29. A multi-colour job's filament goes to the slot holding each colour 🔴
- **Source.** hass-anycubic #47 (Kobra S1 + ACE 2 Pro, cloud): slot 3 read 0 g remaining while the ACE's screen showed plenty.
  Answers V2 in BEHAVIOUR: `paint_index` is the material's position in the slicer's list, **not** the ACE slot; it only matches when the
  file's colours happen to sit in slot order.
- Expected, for a job with two or more materials in its breakdown (BEHAVIOUR §3.5):
  - Each material is charged to the ACE slot whose colour `[r,g,b]` equals its `paint_color` exactly and whose material matches
    `material_type` (case-insensitive, ignoring a stray `;`/spaces; an unnamed material on either side matches any). Empty slots
    (`edit_status` 2) are not candidates.
  - Two slots with the same colour and material: the one whose index equals `paint_index` wins if it is among them.
  - Only if **every** material maps to exactly one slot and no two materials share a slot is the mapping used. Otherwise the job is
    split by `paint_index` as today. Single-material jobs are unchanged (the slot that fed it, D24).

**Fixed in hass-anycubic-next@f581ab8.** `model.paint_slot_map` matches each material with filament to the first ACE's
non-empty slot of the exact colour and a loosely matching material (`paint_index` breaks a tie among its candidates) and returns a
mapping only when it is one-to-one; the ledger takes it while the job runs and charges by it, otherwise splits by `paint_index`
as before. Single-material jobs are unchanged. Tests: `test_d29_slot_map` (13 cases), `test_d29_job_charged_to_the_slots_holding_its_colours`,
`test_d29_no_clean_match_splits_by_paint_index`, `test_d29_single_material_job_unchanged`. Open: B6-Q5.

### D30. Kobra X filament boxes: the feeder is box 0, the ACE comes after
- **Source.** hass-anycubic #33 (Kobra X + ACE 2 Pro, 7-channel layout): the panel's **top row (box 0) is the Kobra X's own feeder, the
  bottom row (box 1) the ACE 2 Pro**. Filament changes arrive as print `start` steps: `extfilbox_filament_feeding` with `channel_no`
  and no `unit_no` (the printer's feeder), `ace_filament_feeding` with `channel_no` and `unit_no` 1 (the ACE). Nothing lights up today.
  The reporter also saw "two ACE devices, both active".
- Expected, on a Kobra X (model 20030) with more than one box:
  - `extfilbox_filament_feeding` channel N marks slot N of box 0; `ace_filament_feeding` with `unit_no` U marks slot N of box U.
    A progress update with `channel_no` but no `unit_no` still guesses nothing on a multi-box Kobra X.
  - Box 0's device is named `<printer> Feeder`, model `Built-in feeder`, not an ACE. The ACE behind it is named by its model with no
    " 2" suffix. Device identifiers don't change (no entity moves).
- Everywhere: ACE `model_id` **40002 is "ACE 2 Pro"** (hass-anycubic #41).
- Everywhere: a device the integration no longer reports (printer gone from the account, replaced mainboard, ACE unplugged) can be
  deleted from Home Assistant's device page; a reported printer or box cannot.

**Fixed in hass-anycubic-next@f581ab8.** `box_and_slot_for_feed`: on a Kobra X with more than one box the feeder's step names box 0
and an ACE step with `unit_no` U names box U; an untagged channel names none. Box 0's device is `<printer> Feeder` / `Built-in feeder`,
box 1's `<printer> <model>`; identifiers unchanged. `40002` → `ACE 2 Pro`. `async_remove_config_entry_device` allows deleting a device
whose identifiers the entry no longer reports (a printer the cloud reports deleted counts as not reported). Tests:
`test_d30_feeder_and_ace_devices`, `test_d30_feeding_steps_mark_their_box`, `test_d30_ace_2_pro_everywhere`,
`test_d30_only_devices_no_longer_reported_can_be_deleted`, `test_d30_nothing_deleted_while_not_running`, and the updated
`test_d10_box_mapping` rows. Open: B6-Q6.

### D31. Electricity per print (discussion #46)
- **Source.** hass-anycubic discussion #46: users with a metering smart plug want each job's electricity cost next to its filament cost.
- Expected:
  - An options step "Energy and electricity cost": an energy sensor (device class energy), a fixed price per kWh (0 = not set) and an
    optional price entity (sensor / input_number / number). The price entity wins whenever it reads a number. Clearing the sensor
    switches the feature off.
  - Each rise of the meter while **exactly one** printer on the entry is printing is added to that job, priced at the price in force at
    that reading. Wh/kWh/MWh are converted; a drop, a non-number or a jump over 5 kWh is ignored. Kept across a restart mid-print.
  - When the job is no longer in progress its totals become the last job's.
  - Sensors (created once they have a value, so installs without a meter get none): `job_energy` (kWh, so far; 0 from the job's start),
    `job_electricity_cost` (so far; 0 from the start when a price is set), `last_job_energy`, `last_job_electricity_cost`,
    `last_job_total_cost` (filament cost + electricity cost of the last job, whichever are known). Monetary ones in Home Assistant's
    currency, no state class. No price → costs unknown, never 0.
  - Translations for every language the beta ships.

**Fixed in hass-anycubic-next@f581ab8.** Options step `energy` ("Energy and electricity cost": `energy_sensor`,
`energy_price_per_kwh`, `energy_price_entity`); `energy.py` books each meter rise to the one printing job at the price in force,
converts Wh/MWh, ignores drops, non-numbers and jumps over 5 kWh, keeps the job across a restart (store `anycubic_cloud.energy.<entry>`)
and moves it to the last job when it ends. Sensors `job_energy`, `job_electricity_cost`, `last_job_energy`,
`last_job_electricity_cost`, `last_job_total_cost`, created once they have a value; costs in Home Assistant's currency, no state
class, unknown without a price. English strings (the only language shipped; since Beta 12, D45, also `de`, `es`, `fr`, `nl`
and `zh-Hans`). Tests: `test_d31_*`. Open: B6-Q7.

### D32. The card's drying bar fills as drying goes on
- **Source.** #33: seven minutes into a six-hour dry the card's drying bar was nearly full; it showed time remaining as the fill.
- Expected: the card's drying progress is elapsed / total (clamped 0–100 %), like the print bar and the panel. The text stays the minutes
  remaining.

**Fixed in hass-anycubic-next@f581ab8.** The card's Dry Time bar is `dryingElapsedPercent` (elapsed ÷ total, clamped); the text is still
the minutes left. Frontend `1.0.0-beta.4` (Python package `1.0.0b4`). Test: `frontend/tests/format.test.ts` "drying elapsed share
fills the card's bar (D32)". Open: B6-Q8 (the panel's figure).

### Beta 6 acceptance — 2026-11-23, `clean/beta6` @ `6651f14` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` `clean/beta6` @ `ae5ccdd` (0.1.4)

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b5, 145 entities), Home Assistant 2026.10.2, the real Kobra S1
in LAN Mode, for 30 minutes; then the same run directory restarted. A two-colour job was sliced for the test (two 15 × 15 × 1.2 mm cubes,
PLA `#2196F3` → ACE slot 1, PLA `#F0F0ED` → ACE slot 2; 3.36 g, 6 colour changes) and started over LAN by URL with both slots mapped.
D31 used the house's printer plug (`sensor.3d_printer_energy`) mirrored into the test instance, at 0.25 per kWh. Similarity and the secret
scan on the final commits of both repositories.

- The entry loads; data unchanged; options changed only by the energy step set during the test. No entity id changed, the three devices are
  kept. **All 117 compared entities match live** in value and unit. The log is clean. Saving the energy options reloaded the entry mid-print;
  it was back, still printing, within 5 s.
- **D31:** the options step and its two "so far" sensors appear as specified, and `last_job_*` are set when the job ends. On this house the
  plug's energy sensor only updates about every 30 minutes (17:50, 18:04, 18:34), so the first job fell entirely between two readings
  (0 kWh booked, the 59 Wh arriving a minute after the job ended), and the second booked 0.001 kWh. That is the specified behaviour; the
  release notes tell users to use a plug that updates every minute or two.
- **D29 not exercised on hardware.** A job started over LAN carries no per-material breakdown, so D29's matching (which needs one, from the
  cloud) never runs. The 3.36 g job was charged **3.6 g, all to slot 1** (slot 2 unchanged); live 3.0.0b5 did the same with both runs. This
  is not a regression (see "LAN multi-colour" below). D29's cloud path stands on its tests.
- **A Home Assistant restart across the end of a job charges nothing.** The first run's Home Assistant stopped at 18:33:50; the printer
  reached 100 % at 18:32:52 and reported `free` by 18:34:43. After the restart the job read `idle` and no filament was charged. (2.x has the
  same gap for LAN jobs.) Recorded for a later beta, not blocking.
- D26–D28 and D30 are not reachable from a LAN-Mode S1 with one ACE; they stand on their tests. D32 is the card's formula; tested in
  `frontend/tests`.
- Similarity unchanged (integration 40/12/7; cloud client 25/23/6); the new `energy.py`, `kinesis.py` and `sigv4.py` have no run above 4
  lines. The secret scan found 0 hits in 188 files.

**Result: Beta 6 accepted.** Merged next #13 and anycubic-cloud-client #6; `anycubic-cloud-client` 0.1.4 released.

## Beta 7 — feature requests and findings (D33–D36)

### D33. Grams used per ACE slot, for Spoolman
- **Source.** hass-anycubic #31 (Kobra S1 + ACE Pro, Spoolman user); in 2.x on `dev` for 2.9.12.
- Wanted: each slot's reel usage as its own sensor, so an automation can note it when a print starts and book the difference against
  the spool in Spoolman when it ends.
- Expected:
  - Alongside every `…ace_slot_N_filament_remaining` sensor 3.0 creates, a sensor with key `…ace_slot_N_filament_used` (same
    prefix and device as its `filament_remaining` sibling; unique id built the same way as every other entity, per COMPAT).
    English name `ACE slot N filament used`; named in every language the beta ships.
  - State: the slot's `filament_used_g` from the filament store (COMPAT §6), rounded to 0.1 g. Unit grams, device class weight,
    state class **total increasing**, display precision 1. Disabled by default, like the other per-spool entities.
  - It is the same counter `filament_remaining` is worked out from, so `spool weight − filament used = filament remaining` holds
    whenever both have a value.
  - Unknown (not 0) when the slot is empty (`edit_status` 2), exactly when `filament_remaining` is unknown.
  - It moves only when a finished or cancelled job is charged to the slot (one step, never during a print); it returns to 0 when the
    slot gets a different reel or on `reset_spool`, and to the remembered total when a known reel is put back.
- Not a change: no existing entity, unique id, store key or state moves.

**Fixed in hass-anycubic-next@d7ad70e.** `ace_slot_N_filament_used` (N = 1–4, and 5–8 on a second ACE) sits beside its
`filament_remaining` sibling on the same device, unique id `<MAC>-ace_slot_N_filament_used`; grams, device class weight, state class
total increasing, display precision 1, disabled by default; English name `ACE slot N filament used` (English was the only language shipped until Beta 12, D45).
It reads the ledger's `filament_used_g` rounded to 0.1 g on its own (a changed spool weight never moves it), the counter
`filament_remaining` is worked out from, so `spool weight − filament used = filament remaining` holds up to each figure's own 0.1 g
rounding (they can differ by 0.1 g when the stored grams end in 5 at the second decimal); it has no value on an empty slot exactly when
`filament_remaining` has none. Tests `test_beta7.py::test_d33_the_sensor`,
`test_d33_steps_only_when_a_job_is_charged` (unchanged during a print, one step at the end, the identity after each job),
`test_d33_unknown_on_an_empty_slot`, `test_d33_reel_change_reset_and_restore` (another reel → 0, the known reel back → its total,
`reset_spool` → 0), `test_d33_ledger_reading`, `test_d33_counter_does_not_move_with_the_spool_weight`.

### D34. A multi-colour job started over LAN is charged to one slot (finding, spec to follow)
- **Observed** in the Beta 6 acceptance above: a two-colour LAN job with slots 1 and 2 mapped was charged entirely to slot 1, by 3.0.0b5
  and b6 alike. During the job the ACE's loaded slot (`sensor.…_ace_loaded_slot`, from LAN `multiColorBox` reports) alternated
  1 → 2 → 1 … eleven times, matching the file's colour changes, so the printer does say which slot is feeding.
- **Not yet specified.** Before the behaviour is written, the specification team will capture the raw LAN `print` reports of a multi-colour
  job, to see whether they carry the job's per-material breakdown or per-slot usage. Without one, the split would have to come from the
  feeding slot over time, which is only a rough proxy for grams.

### D35. Beta 3 review leftovers (supersedes PR #9)
- **Source.** The Copilot review of PR #8. PR #9 carried fixes for it but was never merged, and `main` has since moved 30 commits on
  (D9/D14 in `ca9a82f`, D16 in `e033dd3`). Checked against `main` @ `48ee2bb`: one of #9's five points is covered (a run records its
  length while the cloud gives a colour split: the run's feed is now always seen). These four are not:
- Expected:
  1. **D14 — cloud error text in Home Assistant's messages.** The `cloud_unavailable` error (set-up not ready, at both places it is
     raised, and the update failure an outage sets on every cloud coordinator) puts the cloud error's text into its `error`
     placeholder unredacted. It must go through the same text rules D14 applies to log lines, so a token, id or address in a cloud
     error never reaches Home Assistant's UI, repairs or log.

     **Fixed in hass-anycubic-next@d9069d0.** All three places pass `redact_text(str(err))`. Tests
     `test_beta7.py::test_d35_1_setup_error_text_is_redacted`, `test_d35_1_setup_retries_error_text_is_redacted`,
     `test_d35_1_update_failure_is_redacted_on_every_coordinator` (two printers).
  2. **D9 — a JSON document carried as text.** In a diagnostics download, a string value that is itself a JSON object or array (a
     cloud job's `slice_param`) is redacted as plain text only, so keys inside it such as `image_id` survive. Such a string must be
     redacted by the same key and shape rules as the rest of the document and written back as compact JSON. A string that is not a
     JSON object or array is unchanged.

     **Fixed in hass-anycubic-next@d9069d0.** `redact.py` parses a string that starts with `{` or `[` and holds an object or array,
     redacts it with the same rules (printer ids included) and writes it back with `separators=(",", ":")`. Tests
     `test_beta7.py::test_d35_2_json_carried_as_text`, `test_d35_2_cloud_job_slice_param_in_diagnostics`.
  3. **D16 — the colour breakdown survives the other-source merge.** When the same numbered job, followed by both sources, ends on
     one of them, the ending run keeps the other's longest length and fed slots (already so) **and**, if it has no colour breakdown
     of its own, takes the other run's breakdown and slot mapping (D29). Today it is dropped, and the job is charged to one slot.

     **Fixed in hass-anycubic-next@d7ad70e.** Test `test_beta7.py::test_d35_3_colour_breakdown_survives_the_other_source_merge`.
  4. **D16 — a job number first seen on the end record.** A run that never saw its job number while running, but whose end record
     carries one, takes that number before the other-source merge and before charging. Today it is charged without a number, so the
     double-charge protection and the merge cannot recognise it.

     **Fixed in hass-anycubic-next@d7ad70e.** Test `test_beta7.py::test_d35_4_job_number_first_seen_on_the_end_record` (charged once,
     `last_job_id` set, the cloud's end of the same job charges nothing).
- Each needs a test that fails without its fix.

### D36. A second ACE gets slots 5–8, and its filament is tracked 🔴
- **Source.** hass-anycubic #51 (Kobra 4 + two ACE 2 Pro, cloud, diagnostics 2026-12-01). The second unit's device exists with its
  box-level entities only: no per-slot entities, and filament it feeds is charged to no reel. 3.0 has the same gap: per-slot
  entities, feeding and charging read box 0 only. **2.x ships the behaviour below as 2.9.13-beta.1 (2026-12-04)**, so 3.0 must
  match it for an update to keep the entities.
- Data from the report (use it in tests):
  - Second box, slots 1–4: `[255,115,56]`, `[33,39,33]`, `[253,219,39]`, `[61,178,78]`, all `PLA High Speed`, `edit_status` 1.
  - Mid-print the first box reports `loaded_slot` −1 and the second `loaded_slot` 1.
  - The job's paints don't equal any reel exactly (paint `[255,255,0]` against reel `[253,219,39]`), and its `paint_index` values
    are 1, 3 and 5. The cloud project carries no slot mapping.
- Expected:
  - **One slot numbering across units.** Box *b*, slot *s* (0-based) is slot index *b*×4+*s*. Slots 1–4 are the first ACE, unchanged;
    5–8 are the second ACE. Store keys (COMPAT §6) `"4"`–`"7"`, and the stored `feeding_slot` holds this index.
  - **Entities on the second ACE's device** (`…-ace1`), under the second unit's existence rule (`ace2`, kept until it reports, never
    dropped at setup): `ace_slot_5` … `ace_slot_8` and their `_filament_remaining`, `_filament_remaining_percent`, `_spool_weight`,
    `_spool_price`, `_reset_spool` and `_feed` siblings, plus `_filament_used` once D33 ships. Keys are **not** prefixed
    `secondary_` (COMPAT §3.2 corrected). Names `ACE Slot 5`, `ACE slot 5 filament remaining`, … in every language the beta ships.
    Attributes, units, categories and enabled-by-default exactly as the slot 1–4 sibling of the same family. A printer with one ACE
    gets none of them.
  - **Feed** on slot 5–8 feeds box 1, slot N−5.
  - **Which slot is feeding.** The first unit's loaded slot when the second reports none; the second unit's (as 5–8) when the first
    reports none. When both report one (a Kobra X: its built-in feeder and the ACE behind it, D30), none: that stretch of the run is
    credited to no slot. Don't guess.
  - Reel-change detection, the run-out forecast and shortfall, D24 feed accounting and D29 colour matching all cover slots 5–8.
  - **A multi-colour job the colours don't map (D29 fails).** If the run's per-slot feed (D24) was seen on two or more slots, the job
    is split in proportion to that feed. Only otherwise is it split by `paint_index`, as today. An exact colour mapping still wins.
  - **Stray charges from 2.x.** Up to 2.9.12, 2.x split such jobs by `paint_index`, which runs past 4 on a two-unit printer, so a
    2.x store can hold slot entries `"4"`–`"7"` that no reel was ever in. Once, when the store is loaded, drop a slot entry with index
    ≥ 4 that has no `spool_signature`, no `spool_price_per_kg` and `spool_weight_g` equal to the default 1000 g. Keep every other
    entry, including any 2.9.13 wrote for a real second-unit reel.
  - **The card** draws the second unit's reel fill from `ace_slot_{N+4}_filament_remaining_percent` (FRONTEND corrected).
- Not a change: no slot 1–4 entity, unique id, store key or state moves.

**Fixed in hass-anycubic-next@d7ad70e (integration) and 491ecf5 (card).** The libraries already read every unit's slots and
`loaded_slot` (LAN and cloud), so neither changed. `Printer.slot_at(index)` and `ace_loaded_slots` give one numbering across units;
the ledger tracks slots `"0"`–`"7"` and stores `feeding_slot` as that index. Each point:
- Entities: `ace_slot_5`–`ace_slot_8` with the same families as slots 1–4 (`Kind.ACE2`, second ACE's device), names in English, the
  only language shipped. Tests `test_d36_slot_5_to_8_families_match_slots_1_to_4`, `test_d36_one_ace_gets_no_slot_5_to_8`,
  `test_d36_second_unit_entities_follow_its_existence_rule`, `test_d36_slot_5_to_8_settings_use_store_keys_4_to_7`.
- Feed: `test_d36_feed_on_slot_5_to_8_feeds_box_1`.
- Which slot is feeding: `test_d36_which_slot_is_feeding`, `test_d36_both_units_loaded_credit_that_stretch_to_no_slot`,
  `test_d36_fed_only_while_both_report_is_charged_to_no_slot`.
- Reel change, forecast, D24, D29: `test_d36_reel_change_on_slots_5_to_8`, `test_d36_run_out_forecast_on_slots_5_to_8`,
  `test_d36_d24_retract_on_the_second_unit`, `test_d36_exact_colour_mapping_still_wins`.
- Colours that don't map: `test_d36_split_by_feed_when_the_colours_do_not_map` (the report's job, fed from slots 6 and 8),
  `test_d36_feed_on_the_end_record_counts_in_the_split`, `test_d36_split_by_paint_index_when_one_slot_fed`.
- Feed seen while both units report a slot is never given to the slot left at the end, and the forecast is not made against the
  remembered slot meanwhile: `test_d36_ambiguous_feed_is_not_given_to_the_slot_at_the_end`,
  `test_d36_no_forecast_while_both_units_report_a_slot`.
- Stray charges: the filament store moves to minor version 2 (major 1 unchanged); Home Assistant runs the migration from minor 1
  once and writes the store back, so the drop never runs twice. Tests `test_d36_stray_entries_dropped_once` (a real second-unit
  reel, a priced and a weighed entry survive; an entry of the stray shape written later survives the next load),
  `test_d36_beta6_store_loads_unchanged`, `test_d36_drop_stray_slots_rules`.
- Card: `frontend/tests/ace.test.ts` "reads slots 5-8 for the second ACE (D36)"; frontend `1.0.0-beta.5` (Python package `1.0.0b5`).

### Beta 7 acceptance — 2026-12-06, `clean/beta7` @ `19cd182` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.4

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b6, 145 entities, three devices including a second-ACE
device left from 2.x that never reports), Home Assistant **2026.11.3** (the harness moved up from 2026.10.2 to match the house), the
real Kobra S1 in LAN Mode with one ACE Pro, idle, `--actuate`, the built panel and card served and screenshotted. Then the same run
directory restarted with the four new `ace_slot_N_filament_used` sensors enabled. Similarity and the secret scan on `19cd182`.

- The entry loads; data and options unchanged. No entity id changed, the three devices are kept. **All 117 compared entities match
  live** in value and unit. Actuation (light off/on, part fan 20 % → 0) matches live as a witness. The log is clean.
- **D36:** the house's second-ACE device, which has never reported, gets **no** slot 5–8 entity, and the card draws one ACE strip.
  The filament store moves to minor version 2 with its data identical (slots `"0"`–`"3"` only, nothing dropped). After the restart
  the minor-2 store loads unchanged. Two-unit behaviour is not reachable here; it stands on its tests and on the 2.x beta testers
  (hass-anycubic 2.9.13-beta.1 has the same behaviour).
- **D33:** four sensors, disabled by default, on the ACE Pro's device. Enabled: slot 1 179.5 g, slot 2 710.5 g, slot 3 428.9 g (the
  stored `filament_used_g` rounded), unit g, device class weight, state class total increasing; `spool weight − filament used =
  filament remaining` exactly on all three (1000 − 179.5 = 820.5 and so on). Slot 4 reads unavailable exactly when its
  `filament_remaining` does (as on live). No print was run, so the step at the end of a job stands on its tests. The clean team's
  note under D33 (the counter is rounded on its own, so the identity holds to within each figure's 0.1 g) is accepted: a total
  increasing sensor must not fall when the spool weight is edited.
- **D35:** none of the four points is reachable from a LAN-Mode S1 at rest (a cloud outage, a cloud job's `slice_param`, a job followed
  by both sources); they stand on their tests, each shown to fail without its fix.
- The panel and card load with no console error and show `1.0.0-beta.5`. The only page error is the test dashboard's stock
  picture-entity for the cloud camera, which a LAN-Mode printer does not provide ("Camera not found"); not the integration.
- Similarity unchanged (integration 40/12/7: the printer's error-code table, filament densities and imports), compared against 2.x
  including its own slot 5–8 code. The secret scan found 0 hits in 143 files and the built frontend.

**Result: Beta 7 accepted.** Merged next #15 (`badd3e8`). No library changed.

## Beta 8 — reports from the 2.x and 3.0 betas (D37–D40)

Four reports, 2026-12-10 to 2026-12-16. Each is fixed in 2.x for 2.9.13-beta.2 (with `anycubic-cloud-api` 0.4.39); 3.0 has the
same behaviour in all four, found by reading 3.0.0-beta.7 and, for D37, from a tester's diagnostics.

### D37. A second ACE is read from the printer list: the printer's own record names the first alone 🔴
- **Source.** hass-anycubic #51, a clean install of 3.0.0-beta.7 (diagnostics 2026-12-10): Kobra 4 with two ACE 2 Pro, mid-print
  from both units. No second-ACE device, no `ace_slot_5`–`ace_slot_8`, ledger slots `"0"`–`"3"` only. That install ran as a web-token
  client (`cloud.auth_mode` 1, `mqtt.possible` false), so the poll was its only source.
- **Observed**, in three diagnostics of that printer (2.9.12 mid-print, 2.9.13-beta.1, 3.0.0-beta.7):
  - **E6, the printer record:** `multi_color_box` is a single **object**, the first unit, on a printer with two. The same record has
    two `multi_color_box_version` entries (`box_id` 0 and 1) and `max_box_num` 2.
  - **E4, my printers:** the same printer's row has `multi_color_box` as an **array** of both units, each with its `id`, `model_id`
    40002, four slots and its own `loaded_slot`. Mid-print the row read −1 for the first unit and 1 for the second (the second unit
    was feeding) while E6 showed only the first unit, at −1.
  - So PROTOCOL B §10 Q4 ("an object for one ACE and an array for several", of E6) is not what E6 does: E6 gives the first unit
    whatever the count, and the array is E4's. Corrected in `anycubic-cloud-client` `docs/PROTOCOL.md` (§2.1, §2.3.10, Q4).
  - 3.0 takes the unit list from E6 on every poll, whole. Without cloud MQTT the second unit therefore never exists. With it, the
    second unit exists from a `multiColorBox` report until the next poll puts the one-unit list back.
- **Expected:**
  - **Every unit, every poll.** A cloud printer whose record gives a second unit away (more than one `multi_color_box_version`
    entry, or more than one unit already known) has its units read from its E4 row on every poll: every unit with its slots, loaded
    slot, temperature, humidity, drying and feed status, the fields E6 gives for the first. One E4 request a poll for the account,
    not one a printer, and none for an account with no such printer.
  - **E6 never takes a unit away.** A unit list naming fewer units than are known updates the units it names, by `id`, and keeps
    the others: the merge rule PROTOCOL C §4.10 already gives for `getInfo`.
  - **D12 stands.** Once the printer has reported a unit's loaded slot itself, a polled record does not put an older one back. A
    client with no cloud MQTT has only the polled one, and uses it: D36's "which slot is feeding" reads the E4 row's `loaded_slot`
    values, so a web-token install charges a print fed from the second unit to slots 5–8.
  - **It can only add.** E4 failing, timing out, or lacking a readable row for the printer leaves the units as they were known and
    does not fail the poll or mark anything unavailable.
  - **On a clean install with no cloud MQTT**, the first refresh creates the second unit's device and its entities under D36's
    existence rule, exactly as a `getInfo` report would have.
- Data for tests (shapes from the report; ids there are redacted, use 0 and 1): E6 with `multi_color_box` an object for unit 0,
  `multi_color_box_version` `[{"box_id": 0, …}, {"box_id": 1, …}]`, `max_box_num` 2; the E4 row with `multi_color_box` an array of
  two units of `model_id` 40002, `loaded_slot` −1 and 1, and D36's slot colours for the second.
- Each point needs a test that fails without it. Not reachable on the house's printer (one ACE): it stands on its tests and on the
  tester, as D36 does.

**Fixed in anycubic-cloud-client@07dc476 (clean/beta8, PR #7) and hass-anycubic-next@9f2ee10.** The library reads the E4 row's
`multi_color_box` (`PrinterSummary.ace_units`, every unit parsed as E6's are) and says when E6 gives a second unit away
(`PrinterDetail.has_several_ace_units`, more than one `multi_color_box_version` entry). The integration merges both by `id`. Tests in
`tests/test_beta8.py` (and the library's `tests/test_beta8.py` for the parsing), each shown to fail without its part of the fix:
- Every unit, every poll; one E4 request a poll for the account, none without such a printer: **Fixed in hass-anycubic-next@9f2ee10.**
  Tests `test_d37_one_printer_list_request_per_poll_per_account` (two such printers, one E4 a poll, one E6 each),
  `test_d37_no_printer_list_request_without_a_second_unit`, `test_d37_more_than_one_unit_known_reads_the_list`.
- E6 never takes a unit away: **Fixed in hass-anycubic-next@9f2ee10.** Test `test_d37_the_record_never_takes_a_unit_away` (unit 0
  updated by `id`, unit 1 kept, places kept); boxes without an `id` cannot be matched and are still replaced whole
  (`test_d37_boxes_without_ids_are_replaced_whole`).
- D12 stands; a client without cloud MQTT uses the row's `loaded_slot`: **Fixed in hass-anycubic-next@9f2ee10.** Test
  `test_d37_d12_stands` (the row's −1/1 makes slot 6 the feeding slot; a printer report of slot 3 on the second unit is not put back by
  the next row).
- It can only add: **Fixed in hass-anycubic-next@9f2ee10.** Tests `test_d37_the_list_can_only_add` (cloud error, timeout, no row for the
  printer, a row without units: units as known, E6 still updates unit 0, the poll succeeds, no slot entity unavailable) and
  `test_d37_failed_list_on_a_clean_install_fails_nothing`.
- A clean install with no cloud MQTT: **Fixed in hass-anycubic-next@9f2ee10.** Test
  `test_d37_clean_install_first_refresh_creates_the_second_unit` (a web-token entry: after the first refresh the `…-ace1` device exists
  as an ACE 2 Pro with `ace_slot_5`–`ace_slot_8` and exactly the slot 1–4 families on it), and
  `test_d37_web_token_print_from_the_second_unit_charged_to_slots_5_to_8` (a print fed from the second unit's slot 2 is charged to store
  key `"5"`, and nothing else).
- Not changed: no unique id, device identifier, store key or state format. A cloud MQTT `getInfo` naming every unit still replaces the
  list whole, as anycubic-lan applies it.

### D38. A colour that sits on exactly one reel is charged to it, and "PLA" is "PLA High Speed"
- **Source.** hass-anycubic #51 on 2.9.13-beta.1 (diagnostics 2026-12-10): a job printed from slots 3, 4 and 6; slot 6 was charged
  nothing and the first unit's reels took it all.
- **Observed.** The job's materials, from its cloud record: `paint_index` 0 white `[255,255,255]` 0.66 g, 1 `[0,156,189]` 0 g,
  2 black `[33,39,33]` 14.96 g, 3 green `[0,128,0]` 5.97 g, all `material_type` `PLA`. The reels, slots 1–8:
  `[241,240,237]`, `[225,6,0]`, `[62,85,171]`, `[61,178,78]`, `[255,115,56]`, `[33,39,33]`, `[253,219,39]`, `[248,129,146]`, every
  one `PLA High Speed`. Two things kept the black from slot 6, and 3.0 has both:
  - The slicer names the plastic and the ACE names the product. D29 compares the two names whole, so `PLA` never equals
    `PLA High Speed` and **no** colour on such a reel can match.
  - D29 is all or nothing: the white and green match no reel, so the black, which matches exactly one, is not placed either.
- **Expected:**
  - **Materials match by family.** Wherever D29 compares a job material's name with a reel's, compare their families: the name up
    to its first space, `+`, `-`, `_` or `/`, without case. `PLA`, `PLA High Speed`, `PLA+` and `pla-cf` are one family; `PETG` and
    `PET` are two. A name missing on either side still matches, as in D29. Nothing else that reads a material (density, drying
    profile, abrasive) changes.
  - **A colour on exactly one reel is certain.** A job material with used > 0 whose colour and family match exactly one slot with a
    reel in it is *pinned* to that slot. Two materials pinned to one slot pin neither.
  - **When D29's whole mapping fails**, in this order:
    1. The run's per-slot feed (D24) was seen on two or more slots **and** every pinned slot is among them: split by that feed, as
       D36 says. Measured beats estimated.
    2. Otherwise, if anything is pinned: each pinned material is charged to its slot at the slicer's share (its `filament_used`
       over the job's total). The rest of the job is divided between the **other** slots the run was seen feeding from, in
       proportion to that feed. With no other slot seen, each remaining material goes to the slot at its `paint_index` only if that
       slot has a reel in it and no pinned material has taken it; otherwise that share is charged to no slot.
    3. Otherwise as today (`paint_index`).
  - An exact mapping (D29) still wins over all of this, and a single-material job is unchanged.
- Worked from the job above (9075 mm), black's share = 14.96 / 21.59:
  - seen feeding 300 mm from slot 3 and 2700 mm from slot 4 → slot 6 gets black's share; slots 3 and 4 get 10 % and 90 % of the rest;
  - seen feeding from slots 3, 4 and 6 (1000, 3000, 6000 mm) → split 10/30/60 by feed;
  - seen feeding from slot 4 only → slot 6 black's share, slot 4 the rest;
  - never seen feeding → slot 6 black's share, white to slot 1, green to slot 4 (their `paint_index`, both with reels); with no reel
    in slot 1 the white is charged nowhere.
  In every case the shares sum to at most the job, and to exactly the job when nothing is left uncharged.
- Each rule needs a test that fails without it.

**Fixed in hass-anycubic-next@8c133b0.** Tests in `tests/test_beta8.py`, each shown to fail without its rule:
- Materials match by family: `material_family()` (surrounding spaces and a stray `;` still do not count, D26/D29), used only by D29's
  comparison. Tests `test_d38_material_family`, `test_d38_families_match_in_the_exact_mapping` (`PLA` → `PLA High Speed`; `PETG` ≠
  `PET`; a missing name matches), `test_d38_family_only_where_d29_compares` (density, drying profile and abrasive still read the whole
  name).
- A colour on exactly one reel is pinned; two pinned to one slot pin neither: tests `test_d38_pins`,
  `test_d38_two_materials_pinned_to_one_slot_pin_neither`, `test_d38_two_pinned_to_one_slot_fall_back_to_paint_index`. Pins are taken
  while the job runs, dropped with a changed breakdown and carried by the other-source merge (`test_d38_a_changed_breakdown_drops_the_old_pins`,
  `test_d38_pins_survive_the_other_source_merge`).
- The three rules in order, with the item's job (9075 mm, black's share 14.96/21.59): `test_d38_case_1_feed_beside_the_pinned_slot`
  (slot 6 black's share, slots 3 and 4 10 %/90 % of the rest), `test_d38_case_2_feed_on_every_slot_wins` (10/30/60 by feed),
  `test_d38_case_3_feed_on_one_other_slot`, `test_d38_case_4_never_seen_feeding` (white to slot 1, green to slot 4),
  `test_d38_case_4_without_a_reel_in_slot_1` (the white charged nowhere), `test_d38_paint_index_taken_by_a_pinned_material`. Every case
  checks that the shares sum to at most the job, and to the job when nothing is left uncharged.
- The rest goes to the *other* slots seen feeding, never a pinned one (B8-A1, acceptance request on #16): no behaviour change;
  `test_d38_feed_only_on_the_pinned_slot` (seen feeding 5000 mm from slot 6 alone: slot 6 gets black's share only, white to slot 1,
  green to slot 4) and `test_d38_rest_to_the_unpinned_slot_alone` (green pinned to slot 4, never seen feeding; feed on slots 6 and 3:
  the white goes to slot 3 alone, slot 6 gets black's share only). Both fail when the rest is shared with the pinned slots.
- An exact mapping still wins and a single-material job is unchanged: `test_d38_exact_mapping_still_wins`,
  `test_d38_single_material_job_unchanged`.
- Two Beta 6 tests charged a job with one colour on one reel by `paint_index`; they now expect D38's split
  (`test_d29_a_changed_breakdown_drops_the_old_slot_map`) or use colours no reel holds (`test_d29_no_clean_match_splits_by_paint_index`).

### D39. Elapsed time follows the printer, not the job list's own figure
- **Source.** hass-anycubic #55 (Kobra S1, cloud and MQTT, 2.9.12). During a 6 h print `job_time_elapsed` read
  `3 → 3358 → 4 → 3358 → 5 …`: the printer's counter over MQTT, and a constant 3358 min at every cloud refresh. After the job, MQTT
  went quiet and it stayed at 3358. The printer's own counter ended at 369, the slicer's estimate. An earlier, shorter job showed
  1393 the same way.
- **Observed in 3.0 by reading:** a polled job takes its elapsed time from the job record's top-level `print_time`, and a poll
  replaces every field the record has, so a pushed elapsed time is overwritten at each poll in the same way.
- **Expected:**
  - The job record's `settings` is the printer's last report as the cloud relays it. Where it has `print_time`, **that** is the
    record's elapsed time, in preference to the top-level `print_time`.
  - Once a pushed report has given this job's elapsed time, a polled record changes it only if the polled figure comes from
    `settings.print_time` and is greater than the one held. Within one job, elapsed time never goes back and never jumps to the
    top-level figure.
  - When the job ends the last figure stays. A record with a different task id is a new job and starts from its own figure.
  - A job never seen over MQTT (a web-token client) reads `settings.print_time` where the record has it, else the top-level figure
    as today.
  - `job_time_remaining` and the printer's lifetime `print_time_total_*` values are not part of this.
- **Open.** That `settings.print_time` in the record tracks the printer correctly is taken from the 2.x library's reading of it,
  not from this report: the reporter has been asked for a diagnostics file taken mid-print. If it shows otherwise, the second and
  third points still hold and the first is dropped.
  **Settled 2026-12-17 by that file (see D42): it does, and the first point stands.**
- Tests: the series above must come out as `3, 4, 5, …, 369` and stay at 369 after the job; a restart mid-job followed by a poll
  before any report; a new task id.

**Fixed in anycubic-cloud-client@07dc476 (`JobSettings.print_time`) and hass-anycubic-next@71ab896.** The preference for
`settings.print_time` over the top-level figure is in one place, `model.polled_elapsed()`; dropping the first point means changing that
function alone. Tests in `tests/test_beta8.py`, each shown to fail without its part:
- `settings.print_time` preferred: `test_d39_restart_mid_job_then_a_poll_before_any_report` (120 from `settings` beside 3358).
- A pushed figure is changed by a poll only from `settings` and forward; never back, never the top-level figure:
  `test_d39_the_reported_series` (the item's series reads 3, 4, 5, …, 369, through the libraries' parsers, with refreshes both without
  `settings.print_time` and with it lagging) and `test_d39_through_home_assistant` (the sensor).
- The last figure stays after the job; a new task id starts from its own figure: `test_d39_the_reported_series` (369 after the job,
  whatever the record says), `test_d39_a_new_task_id_starts_from_its_own_figure`.
- A job never seen over MQTT: `test_d39_a_job_never_seen_over_mqtt`, `test_d39_restart_mid_job_without_settings_figure` (the top-level
  figure as today until the printer gives its own).
- `job_time_remaining` and the lifetime totals are untouched: `test_d39_remaining_time_and_lifetime_untouched`.

### D40. No deprecated device-registry call on Home Assistant 2026.12
- **Source.** hass-anycubic #54 (2.9.12 on Home Assistant 2026.12.2). 3.0.0-beta.7 was read against the device registry of
  2026.12.2, where a device info is a dataclass and a device belongs to one config entry.
- **Observed in 3.0 by reading** (each is logged by Home Assistant as a deprecated use by a custom integration, with the release
  it stops working in):
  - reading `DeviceInfo.__optional_keys__` to find out whether `via_device_id` exists (2027.12);
  - `update()` on a device info to add the link to the printer (2027.12);
  - unpacking a device info into `async_get_or_create` (2027.12);
  - reading `DeviceEntry.config_entries` when a deselected printer's device is removed (2027.10);
  - `async_update_device(remove_config_entry_id=…)` in the same place (2027.8).
- **Expected.** On Home Assistant 2026.12 the log has no line from `homeassistant.helpers.frame` naming `anycubic_cloud` after: set
  up of a cloud entry and of a LAN entry, entity creation for a printer with an ACE, deselecting a printer in the options, and a
  DHCP discovery of a printer already set up. The integration still loads and behaves the same on the oldest release `hacs.json`
  allows. An ACE's device stays linked to its printer's device on both.
- Acceptance runs the upgrade test on 2026.12 and searches the log. Tests model whichever registry shape the installed Home
  Assistant does not have.

**Fixed in hass-anycubic-next@4cdfee9.** A device info is built whole from plain fields (`entity.device_fields`): its field names come
from `dataclasses.fields()` on 2026.12 and from the TypedDict keys before; it is never updated, indexed or unpacked; the printer's
device is registered from the plain fields; a deselected printer's device is recognised by `config_entry_id` where a device has one
entry, `config_entries` and `remove_config_entry_id` only where it does not. A sixth use was found on 2026.12 and removed with them:
setting `DeviceInfo['connections']` by key. Tests in `tests/test_beta8.py`:
- `test_d40_no_deprecated_use_reported`: on the installed Home Assistant, set-up of a cloud entry (two printers, one with two ACE units)
  and of a LAN entry with two ACE units, entity creation, deselecting a printer and a DHCP discovery of a printer already set up log
  nothing from `homeassistant.helpers.frame` naming this integration; the ACE devices hang off their printer's device. It fails on
  2026.12.2 with 3.0.0-beta.7's `entity.py` or `__init__.py` (the reports above).
- The shapes the installed release lacks: `test_d40_device_info_fields_of_every_shape`,
  `test_d40_device_info_built_whole_in_the_other_shape` (a dataclass device info that fails on any mapping use or TypedDict key read;
  `via_device` before 2026.9), `test_d40_the_owner_of_a_device_in_every_shape`, `test_d40_the_installed_shape`,
  `test_d40_deselected_printer_device_removed`.
- Run in full on Home Assistant 2025.10.0 (the oldest `hacs.json` allows), 2026.2.3 and 2026.10.4 (CI's two) and 2026.12.2: 562
  passed on each.

### Beta 8 acceptance — 2026-12-16, `clean/beta8` @ `de87621` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` `clean/beta8` @ `78c75a2`

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b7, 149 entities, three devices including a second-ACE
device that never reports), Home Assistant **2026.12.2** (the harness moved up from 2026.11.3 to match the house), the real Kobra S1 in
LAN Mode with one ACE Pro, idle, `--actuate`. The same test on 3.0.0b7 as a control. Two probes for D40's situations the upgrade test
does not reach. The #51 reporter's own cloud records read with the library branch. 21 mutations of the new code. Similarity and the
secret scan.

- The entry loads; data, options, devices and the filament ledger are unchanged, no entity id changed and none was added. **All 117
  compared entities match live** in value and unit. Actuation (light off/on, part fan 20 % → 0) matches live as a witness.
- **D40:** 3.0.0b7 logs **four** deprecated uses at set-up on 2026.12.2 and a fifth when a deselected printer's device is removed;
  this build logs **none**, in set-up, in a DHCP discovery of the configured printer (still refused as already configured; an unknown
  printer is still offered) and in removing a deselected printer and its ACE (both removed, the others kept). The ACE devices stay
  linked to the printer. The house's entry is a cloud entry in LAN Mode, so a **LAN-only** entry stands on the tests.
- **D37:** not reachable here: one ACE, LAN Mode on, and the snapshot's cloud sign-in expired on 2026-11-15, so **no cloud poll ran**.
  With the reporter's records (ids 0 and 1 put back, the diagnostics redact them) the library reads one unit from E6 and says it gives
  a second away, and both units from the E4 row with the second one's loaded slot 1. The rest stands on the tests and on the tester.
- **D38, D39:** no print was run and no cloud job was polled; they stand on their tests. D39's 'Open' note is still open.
- **Mutations:** 20 of 21 caught at `da09f76`. The survivor (the rest of a job shared with a pinned slot) was sent back as B8-A1 and
  closed by two tests in `de87621`: 21 of 21. The suite passes locally (565) and in CI.
- Similarity unchanged (integration 40/12/7: the error-code table, filament densities and imports; at most 7 in the files this beta
  changed), compared against 2.x including its own fixes for the same reports. The secret scan found 0 hits in 145 files.

**Before release.** The accepted tree pinned `anycubic-cloud-client==0.1.4`, which has no `has_several_ace_units`: with it every cloud
poll would raise. `anycubic-cloud-client` 0.1.5 was released from `7841a9f` (the accepted library plus its version) and the pins in
`manifest.json` and `requirements_test.txt` moved to it; the suite passes against the published package (565).

**Result: Beta 8 accepted.** Merged next #16 (`8c947ad`) and cloud-client #7 (`3108f6a`); `anycubic-cloud-client` 0.1.5 released.

## Beta 9 — the ReSpool contract, and a report from 2.9.13-beta.2 (D41–D42)

D41 is for the ReSpool integration. D42 is a report from 2.9.13-beta.2, fixed in 2.x for 2.9.13-beta.3 (with
`anycubic-cloud-api` 0.4.40); 3.0 has the same behaviour, found by reading 3.0.0-beta.8.


### D41. A per-slot usage contract that another integration can rely on
- **Source.** The ReSpool Home Assistant integration (`respool`, MIT, a separate project by the same author) keeps a spool
  registry across printer brands. For Anycubic it reads this integration's entities through Home Assistant only; it never imports
  this integration or talks to the printer. 2.x 2.9.13 already ships what it needs, but 3.0's COMPAT per-slot families (§3.2,
  the line listing `ace_slot_N`, `ace_slot_N_filament_remaining`, …) do not list `ace_slot_N_filament_used`, and nothing in 3.0
  says which attributes other integrations may depend on.
- **Expected.** For every ACE slot N (1–4 on the first ACE, 5–8 on the second, as D36):
  - `sensor.…_ace_slot_N_filament_used` exists, as in 2.x: grams charged to the reel in that slot, `state_class`
    `total_increasing`, unit g, disabled by default. It steps once when a job's charge is settled and falls back when the slot
    gets a different reel. A job whose usage cannot be attributed charges nothing (BEHAVIOUR §3.5) and does not move it.
    **Already holds — test `test_d41_filament_used_exists_for_every_slot`, `test_d41_filament_used_steps_once_when_a_charge_is_settled`,
    `test_d41_an_unattributed_job_moves_nothing`** (in `tests/test_beta9.py`; D33's tests in `tests/test_beta7.py` cover the rest).
  - The slot sensor `…_ace_slot_N` keeps the attributes `slot`, `sku`, `color_hex`, `colors_hex`, `spool_loaded` with the meanings
    and types 2.x gives them, `sku` being the string the tag carries (the ReSpool app writes `<BASE>-<UID6>` there).
    **Already holds — test `test_d41_slot_sensor_attributes`** (slots 1, 2 and 6) for `sku`, `color_hex`, `colors_hex`,
    `spool_loaded`. Types and meanings in COMPAT §3.4 (QUESTIONS B9-Q2, answered).
    **B9-A1 — `slot` is the key's N, 1–8 (`ace_slot_6` reads 6, not 2): fixed in hass-anycubic-next@0f830b3** — tests
    `test_d41_b9_a1_slot_is_the_keys_number`, `test_d41_slot_sensor_attributes[6-1]`. The units' `spool_info` (read by the card)
    still counts 1–4 per unit.
  - `number.…_ace_slot_N_spool_weight` stays writable through `number.set_value`, and a value set that way is what the slot's
    remaining weight is computed from, exactly as when the user sets it in the UI.
    **Already holds — test `test_d41_spool_weight_through_the_service`** (slots 1 and 6, through `number.set_value`).
  - These three are listed in `COMPAT.md` as a **public contract**: their keys, unique ids, units and attribute names do not change
    within 3.x.
    **Fixed in hass-anycubic-next@0282dee** (COMPAT §3.4, and `ace_slot_N_filament_used` in §3.2's family list); test
    `test_d41_the_public_contract_is_in_compat` keeps the table and the code in step.
- **Optional, if cheap.** An event `anycubic_cloud_slot_charged` fired once per slot charged when a job's charge is settled:
  `{device_id, slot, grams, sku, job_id}` (`device_id` of the ACE's device). Not required for D41 to pass.
  **Not done (optional).**
- Acceptance: on the upgrade test, `ace_slot_N_filament_used` exists for each slot with the 2.x unique id, rises by the charged
  grams after a finished job, and setting `number.…_spool_weight` through the service changes `ace_slot_N_filament_remaining`.

### D42. A job list figure longer than the job has existed is unknown, not elapsed time
- **Source.** hass-anycubic #55, second report (Kobra S1, cloud and MQTT, 2.9.13-beta.2, a diagnostics file taken mid-print).
  While the printer heated for a new job, `job_time_elapsed` read 967. When printing began it dropped to 2 and counted up
  correctly. The job list in that file, newest first:

  | `print_status` | top-level `print_time` | `settings.print_time` | `create_time` to `end_time` |
  |---|---|---|---|
  | 1 (printing, minute 4) | 967 | 4 | still running |
  | 2 | 1571 | 368 | 378 min |
  | 2 | 1561 | 368 | 380 min |
  | 2 | 1184 | 368 | 379 min |
  | 2 | 3358 | 369 | 380 min |
  | 2 | 369 | 369 | 380 min |
  | 2 | 51 | 51 | 58 min |
  | 2 | 264 | 264 | 271 min |

  On this printer the top-level figure is sometimes right and sometimes several times the job's whole life, while
  `settings.print_time` is right in every record. **This settles D39's open point:** `settings.print_time` tracks the printer, and
  D39's first point stands.
- **Observed in 3.0 by reading:** until the record's `settings` carries `print_time` (the printer has not yet reported on the job,
  as while it heats), a polled job that is new takes the top-level figure as it stands. 3.0 therefore shows the same 967 until
  `settings.print_time` or a pushed report arrives, after which D39 corrects it.
- **Expected:**
  - The top-level `print_time` is used only if it is no more than the limit: the whole minutes from the record's `create_time` to
    its `end_time` (to now for a job with no end yet, `end_time` absent or 0), plus 3 for rounding and for the server's and Home
    Assistant's clocks differing. Above the limit the job's elapsed time is unknown: `job_time_elapsed` has no value (`unavailable`, BEHAVIOUR §0.3)
    rather than the figure.
    **Fixed in hass-anycubic-next@1583574** (`model.elapsed_limit`, used by `model.polled_elapsed`; now from `Printer.clock`).
    Tests `test_d42_running_record_heating_reads_unknown_then_a_pushed_report`, `…_then_a_settings_figure`,
    `test_d42_finished_records_of_the_report`, `test_d42_the_limits_edge`, `test_d42_the_clock_is_the_printers`,
    `test_d42_through_home_assistant` (the sensor shows no value — `unavailable` per BEHAVIOUR §0.3 — never 0; QUESTIONS B9-Q1).
  - `settings.print_time` and pushed reports are taken as D39 says, with no limit.
    **Fixed in hass-anycubic-next@1583574** — test `test_d42_settings_and_pushed_figures_are_never_limited`.
  - A record with no usable `create_time` (absent, or 0 or less) is not limited, as today.
    **Already holds — test `test_d42_no_usable_create_time_is_not_limited`** (kept by the fix, hass-anycubic-next@1583574).
  - The rest of D39 is unchanged. Unknown counts as no figure held: the next figure from `settings.print_time` or a push is
    taken, as for a new job.
    **Fixed in hass-anycubic-next@1583574** — tests `test_d42_rest_of_d39_unchanged`,
    `test_d42_over_the_limit_mid_job_is_unknown_and_holds_nothing` (QUESTIONS B9-Q3); every D39 test in `tests/test_beta8.py`
    passes unchanged.
  - `job_time_remaining` and the printer's lifetime `print_time_total_*` values are not part of this.
    **Already holds — test `test_d42_remaining_time_and_lifetime_untouched`** (the lifetime totals are not read by the changed code).
- Tests, from the table: the running record with no `settings.print_time`, created 4 minutes ago with top-level 967, has no value,
  then 2 after a pushed report of 2 (and, separately, after a poll whose `settings.print_time` is 2); a finished record with
  top-level 1571 over 378 minutes and no `settings.print_time` has no value; one with 369 over 380 minutes reads 369; one with 51
  over 58 minutes reads 51; a record with `create_time` 0 and top-level 967 reads 967; the limit's edge, a figure equal to the
  limit kept and one minute over it without a value; the sensor through Home Assistant showing no value (`unavailable`), not 0.

  **Every case is in `tests/test_beta9.py`, each failing without hass-anycubic-next@1583574:** 967 at 4 minutes → no value → 2 after
  a push (`test_d42_running_record_heating_reads_unknown_then_a_pushed_report`) and after a `settings.print_time` of 2
  (`…_then_a_settings_figure`); every finished row of the table (`test_d42_finished_records_of_the_report`: 1571/378, 1561/380,
  1184/379, 3358/380 → no value; 369/380, 51/58, 264/271 kept); `create_time` 0, below 0 and absent → 967
  (`test_d42_no_usable_create_time_is_not_limited`); the edge (`test_d42_the_limits_edge`); the sensor through Home Assistant
  (`test_d42_through_home_assistant`: `unavailable`, never `0`, per BEHAVIOUR §0.3 — see QUESTIONS B9-Q1).

### Beta 9 acceptance — 2026-12-17, `clean/beta9` @ `dfcc83b` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.5

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b8, 149 entities, three devices including a second-ACE
device that never reports), Home Assistant 2026.12.2, the real Kobra S1 in LAN Mode with one ACE Pro, idle, `--actuate`. The same
test on 3.0.0b8 (`f226aee`) as a control. 19 mutations of the new code. Similarity and the secret scan.

- The entry loads; data, options, devices and the filament ledger are unchanged, no entity id changed and none was added. **All 121
  compared entities match live** in value and unit, as in the control. Actuation (light off/on, part fan 20 % → 0) matches live as a
  witness. The only log line is Home Assistant's custom-integration notice.
- **D41:** the slot sensors read `slot` 1, 2 and 3 with `spool_loaded` true for the three loaded reels; slot 4 is empty and
  unavailable, as in 2.x. A second unit's 5–8 (B9-A1) is not reachable here and stands on its tests. The optional event was not done.
- **D42:** no print was run, so no job record was polled; it stands on its tests, which take every row of the #55 table.
- **Mutations:** 18 of 19 caught (the margin either way, the edge, the end time, the floor at 0, the minutes, `settings` and pushes
  unlimited, unknown holding nothing and never overriding the printer's own figure, the clock, `apply_job` clearing the held figure,
  and `slot` per unit, missing or off by one). The survivor lets a `create_time` of 0 count as usable: its limit is then some 29
  million minutes, so the record is unlimited either way and the mutant is equivalent. The suite passes locally (594) and in CI.
- Similarity unchanged (integration 40/12/7: the error-code table, filament densities and imports; at most 6, imports, in the files
  this beta changed), compared against 2.x 2.9.13-beta.3 and its library 0.4.40, which fix the same reports. The secret scan
  found 0 hits in 149 files.

**Result: Beta 9 accepted.** Merged next #18 (`727d017`). No library changed: the pins stay at `anycubic-lan` 0.1.3 and
`anycubic-cloud-client` 0.1.5.

## Beta 10 — a report from 2.9.13-beta.3 (D43)

D43 is a report from 2.9.13-beta.3, fixed in 2.x for 2.9.13-beta.4 (with `anycubic-cloud-api` 0.4.41). 3.0 has the same
behaviour, found by reading 3.0.0-beta.9.

### D43. A slot in status 5 names the feeding slot only when it is the one slot that says so
- **Source.** hass-anycubic #51, fourth report (Kobra 4, `model_id` 20028, two ACE 2 Pro, `model_id` 40002, cloud with slicer
  sign-in and MQTT, 2.9.13-beta.3). A four-colour test print with every counter reset to 0 first: the slicer's colours were
  mapped by hand to ACE 1 slots 1 and 2 and ACE 2 slots 1 and 2. Three diagnostics files: before, mid-print and after.

  | Reel | Slicer estimate | Charged |
  |---|---|---|
  | ACE 1 slot 1 | 2.54 g | 3.3 g |
  | ACE 1 slot 2 | 1.06 g | 3.08 g |
  | ACE 2 slot 1 (slot 5) | 2.66 g | 0 g |
  | ACE 2 slot 2 (slot 6) | 1.94 g | 1.74 g |

  Slot 6 was charged only because its reel's colour matched the job's colour exactly. The rest was split by which slot was seen
  feeding, and the second unit was never seen feeding.
- **Facts from the files.** In every file, every slot of both units that holds a reel has `status` 5, whether or not it is
  feeding. On the account's printer list, the unit feeding reads `status` 2 with its `loaded_slot`, and the other unit reads
  `status` 1 and `loaded_slot` −1. Mid-print in this report that was the first unit on its slot 2 (0-based 1); in the first #51
  file it was the second unit on its slot 2. So on an ACE 2 Pro, status 5 means "a reel is loaded in this slot", not "this slot
  feeds". The fallback in B15 was taken from a Kobra S1 with one ACE Pro, where only the feeding slot read 5 (`[4, 4, 5, 4]`).
- **Observed in 3.0 by reading.** The first unit's loaded slot falls back to the first slot in status 5 when its `loaded_slot`
  reads −1 (B15, the first unit only). With two ACE 2 Pro:
  - while the second unit feeds, the first reads as loaded on its slot 1 too. Two units report a slot, D36 guesses nothing, and
    the grams fed from the second unit go to no reel.
  - while neither unit feeds (between colour changes, or while the printer heats), the first unit's slot 1 reads as feeding and
    is charged.
- **Expected:**
  - The status-5 fallback gives a slot only when exactly one slot of that unit is in status 5. With none, or with two or more,
    the unit has no loaded slot when its `loaded_slot` reads −1.
    **Fixed in hass-anycubic-next@ec971eb** (`Printer._status_loaded_slot`, used by `Printer.ace_loaded_slot_index`) — tests
    `test_d43_one_unit_every_slot_in_status_5_has_no_loaded_slot`, `test_d43_two_or_no_slots_in_status_5_name_none`
    (two in status 5; none, which already held), `test_d43_two_units_every_slot_in_status_5[-1--1-None]`.
  - The fallback gives no slot while another unit of the same printer reports its own `loaded_slot` of 0 or more. Every unit
    feeds the one nozzle.
    **Fixed in hass-anycubic-next@ec971eb** — tests `test_d43_two_units_every_slot_in_status_5[-1-0-4]` and `[-1-1-5]`,
    `test_d43_the_first_unit_has_no_loaded_slot_beside_the_second` (also `box_info`'s `loaded_slot`),
    `test_d43_one_status_5_slot_gives_way_to_the_second_units_own`, `test_d43_the_cloud_polls_of_the_report` (the detail
    and printer-list polls). "Its own `loaded_slot`" is read as the unit's reported field (QUESTIONS B10-Q2).
  - A unit whose own `loaded_slot` is 0 or more, and a slot the printer's last feed report named (D10, D13), are unchanged.
    **Already holds — test `test_d43_own_loaded_slot_and_feed_reports_unchanged`,
    `test_d43_two_units_every_slot_in_status_5[1--1-1]`** (kept by the fix, hass-anycubic-next@ec971eb).
  - Kobra S1 with one ACE Pro, `loaded_slot` −1 and slot statuses `[4, 4, 5, 4]`: still slot 3 (B15 holds there).
    **Already holds — test `test_d43_kobra_s1_one_ace_pro_b15_holds`** (kept by the fix; `test_ace_readings` in
    `tests/test_entities.py` passes unchanged).
  - BEHAVIOUR B15 gets the first two points as a note.
    **Fixed in hass-anycubic-next@a67e6a6** (the B15 row; the loaded-slot row of §1.9 points to it).
- Tests: two units of four reels each, every slot in status 5. First unit −1 and second 0 feeds slot 5, and second 1 feeds slot 6.
  First unit 1 and second −1 feeds slot 2. Both −1 feeds no slot, and a job that rises meanwhile is charged to no reel. One unit,
  −1, every slot in status 5: no loaded slot. The Kobra S1 case above: slot 3. First unit `[4, 5, 4, 4]` at −1 and second unit
  at 3: slot 8. The #51 print through the ledger: with the polls of the mid-print file plus polls with the second unit feeding,
  slots 5 and 6 are charged, and slot 1 is not charged for the polls when neither unit feeds.

  **Every case is in `tests/test_beta10.py`; each fails without hass-anycubic-next@ec971eb except those marked "already holds"
  above:** every slot in status 5, first −1 and second 0 → slot 5, second 1 → slot 6, first 1 and second −1 → slot 2, both −1 →
  none (`test_d43_two_units_every_slot_in_status_5`), and a job rising meanwhile charged to no reel
  (`test_d43_neither_unit_feeding_charges_no_reel`); one unit at −1, every slot in status 5 → none
  (`test_d43_one_unit_every_slot_in_status_5_has_no_loaded_slot`); the Kobra S1 → slot 3
  (`test_d43_kobra_s1_one_ace_pro_b15_holds`); first `[4, 5, 4, 4]` at −1 and second 3 → slot 8
  (`test_d43_one_status_5_slot_gives_way_to_the_second_units_own`); the #51 print through the ledger, with the mid-print file's
  boxes, the second unit feeding on its slots 1 and 2, and reports between with neither feeding: slots 2, 5 and 6 charged by
  what each fed, slot 1 never (`test_d43_the_51_print_through_the_ledger`; a rise while neither feeds goes to the slot that
  fed last, as D24 says: QUESTIONS B10-Q3). No library changed (QUESTIONS B10-Q1).

### Beta 10 acceptance — 2026-12-21, `clean/beta10` @ `ce78e87` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.5

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b9, 149 entities, three devices including a second-ACE
device that never reports), Home Assistant 2026.12.3, the real Kobra S1 in cloud mode (`--cloud-only`: the entry's LAN Mode is off)
with one ACE Pro, idle, `--actuate`. The same test on `main` at `e379d33` (3.0.0b9) as a control. 8 mutations of the new code.
Similarity and the secret scan. CI on Python 3.13 and 3.14.

- The entry loads; data, options, devices and the filament ledger are unchanged, no entity id changed and none was added. **130 of
  131 compared entities match live** in value and unit; the control matched all 131. Actuation (light off/on, part fan 20 % → 0)
  works over cloud MQTT. The only log line is Home Assistant's custom-integration notice.
- **D43, on the real printer.** The one difference is `sensor.…_ace_loaded_slot`: live 3.0.0b9 reads 1, Beta 10 reads no value.
  The printer was idle: the ACE Pro's box reads `status` 1 and its own `loaded_slot` −1, and its slots read `[5, 5, 5, 4]`, every
  slot holding a reel in status 5. 3.0.0b9's "1" came from the old first-status-5 fallback, the false "feeding slot 1" of #51;
  Beta 10 gives no slot, as D43 says for one unit with several slots in status 5. **New fact:** this Kobra S1 (firmware 2.7.2.7,
  ACE Pro 1.3.863) also marks every reel slot 5 while idle, so B15's `[4, 4, 5, 4]` was a mid-print reading, not the S1's rule.
  While it prints the box names its own slot (D43's third point), so nothing is lost. No print was run.
- **Mutations:** 7 of 8 caught (one slot or several in status 5, the other-unit limit dropped, the unit's own slot 0, the status
  test inverted, the fallback on every unit, no fallback at all, the feed report no longer winning). The survivor reads "another unit's own `loaded_slot` 0 or more" as "above 0": no test has the other unit
  on its first slot. The code is right; the test is requested as B10-A1 (QUESTIONS) for the next beta. The suite passes locally
  (609) and in CI on 3.13 and 3.14 (with `habluetooth<10` for 3.14, `e379d33`).
- Similarity unchanged (integration 40/12/7: the error-code table, filament densities and imports; 1 in the files this beta changed),
  compared against 2.x 2.9.13-beta.4 and its library 0.4.41, which fix the same report. The secret scan found 0 hits in 150 files.
- **Found while testing, not a Beta 10 change.** Anycubic's international MQTT broker presents a certificate for `*.anycubic.com`,
  issued by "AC Root CA", with no subjectAltName: it matches the host only through the common name. OpenSSL 4 no longer falls back
  to the common name, so a Python built on OpenSSL 4 refuses the broker ("Hostname mismatch") and cloud MQTT stops; OpenSSL 3.5
  (Home Assistant's today) accepts it. A future beta must keep cloud MQTT working when Home Assistant moves to OpenSSL 4 (PROTOCOL
  already warns of the missing subjectAltName); the acceptance runs now use a Python on OpenSSL 3.5.

**Result: Beta 10 accepted.** Merged next #20 (`f8e44d1`). No library changed: the pins stay at `anycubic-lan` 0.1.3 and
`anycubic-cloud-client` 0.1.5.

## Beta 11 — cloud MQTT on OpenSSL 4 (D44), and B10-A1

### D44. The international broker is reached on OpenSSL 4, and its name is still checked
- **Source.** Found during the Beta 10 acceptance (above), on a Python built on OpenSSL 4.1.1. Fixed in 2.x for 2.9.13-beta.5
  (with `anycubic-cloud-api` 0.4.42).
- **Facts.** The international broker (`mqtt-universe.anycubic.com`, port 8883) presents a certificate whose subject common name
  is `*.anycubic.com`, issued by Anycubic's own "AC Root CA", with **no subjectAltName**: the host is named only in the common
  name. OpenSSL 3 falls back to the common name when there is no subjectAltName. OpenSSL 4 does not, and Python's
  `hostname_checks_common_name` does not bring it back: with the host name check left to OpenSSL, the handshake fails with
  "Hostname mismatch" and cloud MQTT never connects. With OpenSSL's own name check off, the chain still verifies against
  Anycubic's root on both versions. paho-mqtt 2.x, when the context's own name check is off and the client is not told the
  connection is insecure, calls `ssl.match_hostname`, which Python 3.12 removed.
- **Observed in 3.0 by reading.** `anycubic-cloud-client` leaves the name check to OpenSSL for the international region
  (`mqtt_check_hostname=True`), so on OpenSSL 4 no cloud push arrives and cloud commands fail. Home Assistant runs OpenSSL 3.5
  today, so nothing fails yet.
- **Expected:**
  - On OpenSSL 3 and on OpenSSL 4 alike, cloud MQTT connects to the international broker.
    **Fixed in anycubic-cloud-client@83ad843** (`broker_tls.BrokerTlsContext`, which `mqtt_identity.build_tls_context` uses for the
    international region; OpenSSL's own `check_hostname` is off on every OpenSSL and the context's sockets check the name
    right after the handshake. paho-mqtt takes "not checking names" from the context's `check_hostname`, so it never
    reaches `ssl.match_hostname`) — tests `test_d44_the_international_broker_connects` (it fails on OpenSSL 4.1.1 without
    the fix with "Hostname mismatch", and passes on OpenSSL 3.5 either way), `test_d44_alt_names_and_ip_entries_through_the_client`.
  - Its certificate must still chain to Anycubic's root (the only CA trusted for MQTT) and must still name the host connected
    to: by the DNS names in subjectAltName when there are any, else by the subject common name. A wildcard counts only as the
    whole leftmost label and matches exactly one label; it never stands for a top-level domain (`*.com`). An IP address is
    matched only against IP entries. Names compare without case and without a trailing dot.
    **Fixed in anycubic-cloud-client@83ad843** (`broker_tls.certificate_names_host` and `name_matches`; the chain is still verified by OpenSSL
    against the pinned CA alone, `CERT_REQUIRED`) — tests `test_d44_a_chain_from_another_root_is_refused`, and one case per
    rule in `tests/test_broker_names.py`: `test_d44_rule_the_common_name_without_alt_names`,
    `test_d44_rule_alt_name_dns_entries_come_first`, `test_d44_rule_alt_names_without_dns_entries_fall_back_to_the_common_name`
    (QUESTIONS B11-Q1), `test_d44_rule_a_wildcard_is_only_a_whole_leftmost_label`,
    `test_d44_rule_a_wildcard_is_only_ever_the_leftmost_label`, `test_d44_rule_a_wildcard_matches_exactly_one_label`,
    `test_d44_rule_a_wildcard_never_stands_for_a_top_level_domain` (B11-Q3), `test_d44_rule_an_ip_host_is_matched_only_against_ip_entries`,
    `test_d44_rule_names_compare_without_case`, `test_d44_rule_names_compare_without_a_trailing_dot`.
  - A certificate that names another host, or chains to another root, is refused before any MQTT packet is sent, on every
    OpenSSL. The refusal is logged as a certificate error, as today.
    **Fixed in anycubic-cloud-client@83ad843 and @6cc2cb7** (a mismatch closes the socket and raises `ssl.SSLCertVerificationError`,
    `verify_code` 62, before paho gets the socket; since 6cc2cb7 a read or write before the handshake runs the handshake and the
    check first, so a handshake left to OpenSSL's first read or write is checked too; `CloudMqttClient` logs "Anycubic MQTT connection failed: SSLCertVerificationError: … (host=…)") —
    tests `test_d44_another_host_name_is_refused` (`anycubic.com`, `a.mqtt-universe.anycubic.com`,
    `mqtt-universe.anycubic.net`, `mqtt-universe.anycubic.com.example.net`, `127.0.0.1`),
    `test_d44_a_certificate_naming_another_host_is_refused`, `test_d44_a_chain_from_another_root_is_refused`: the local broker
    receives no packet in each, and the log line is checked. The memory-BIO form (asyncio users) checks too:
    `test_d44_the_memory_bio_form_checks_the_name_too`; a first write with no handshake, over a socket and a memory BIO:
    `test_d44_a_write_before_the_handshake_checks_the_name_too` (fails without 6cc2cb7).
    B11-A1: a refused socket is closed — test `test_d44_a_refused_socket_is_closed` (anycubic-cloud-client@efa77ea; fails without `self.close()`).
  - The China region is unchanged: no name check there, the chain still verified.
    **Already holds — kept by the fix (anycubic-cloud-client@83ad843):** China gets a plain context as before — tests `test_d44_china_is_unchanged`
    (a certificate for another name connects, another root is refused), `test_d44_the_international_context_checks_the_name_itself`,
    `test_china_waives_only_the_hostname_check`.
- Tests: a chain of the same shape built in the tests (a private root without keyUsage, a leaf named only by its common name
  `*.anycubic.com`), served locally and reached through the same MQTT client the library uses: `mqtt-universe.anycubic.com`
  connects; another host name is refused; a chain from another root is refused. The name rules above, each in a case. These
  tests run in CI on a Python built on OpenSSL 4 as well as on the usual one, and the connect test fails on OpenSSL 4 without
  the fix.

  **Every case is in `anycubic-cloud-client` `tests/test_beta11.py` (through `CloudMqttClient` with its own paho-mqtt client,
  public API only) and `tests/test_broker_names.py` (anycubic-cloud-client@83ad843, @6cc2cb7).** `tests/tls_chain.py` builds the chain at test time (a root with
  `basicConstraints` only; a leaf named only by CN `*.anycubic.com`, `basicConstraints` CA:TRUE as on the real broker, SHA-256
  because `cryptography` no longer signs SHA-1) and serves it from a local TLS MQTT broker that asks for the client
  certificate; host names resolve to it in the test only. Runs, with `src/` at `main` ("without") and at anycubic-cloud-client@6cc2cb7 ("with"):

  | Python | OpenSSL | Without the fix | With the fix |
  |---|---|---|---|
  | Homebrew 3.14.11 (local) | 4.1.1 | `test_d44_the_international_broker_connects` **fails** ("Hostname mismatch, certificate is not valid for 'mqtt-universe.anycubic.com'"); 10 others pass | 498 passed, coverage 99.34 % |
  | uv 3.13.18 (local) | 3.5.10 | 11 passed | 498 passed, coverage 99.34 % |
  | CI `test (OpenSSL 4, Homebrew python@3.14, macOS)` | 4.1.1 | — | 498 passed |
  | CI `test (3.13)`, `test (3.14)` (Ubuntu) | 3.5.5 | — | 498 passed |

  The CI job on OpenSSL 4 prints `ssl.OPENSSL_VERSION` and fails unless it is 4.x. uv's CPython 3.14.11 bundles OpenSSL
  3.5.10, not 4 (QUESTIONS B11-Q2), so the job uses Homebrew's `python@3.14`, which links `openssl@4`, on `macos-latest`.
  Also checked locally, not as a test: a leaf of the real shape **signed with SHA-1** (made with the `openssl` tool) connects
  through the 0.1.6 context on OpenSSL 4.1.1 and 3.5.10, and `anycubic.com` is refused on both.
- A library release (`anycubic-cloud-client` 0.1.6) and the integration's pin moved to it.
  **Done in anycubic-cloud-client@83ad843** (version 0.1.6, branch head `02b5b87`; not tagged or published) **and hass-anycubic-next@6ee2f02** (`manifest.json` and `requirements_test.txt` pin
  `anycubic-cloud-client==0.1.6`; until it is on PyPI, CI installs it from the library's `clean/beta11` branch first, the
  `LIBRARY_SOURCE` step in `.github/workflows/tests.yaml`, which goes once 0.1.6 is published).

### B10-A1 (carried from Beta 10)
- See QUESTIONS B10-A1: a test with the other unit on its own slot 0 (first unit `[4, 5, 4, 4]` at −1 → slot 5), failing if
  "0 or more" becomes "above 0".
  **Done in hass-anycubic-next@6ee2f02** — test `test_b10_a1_the_second_unit_on_its_first_slot` in `tests/test_beta10.py`: first unit
  `[4, 5, 4, 4]` at −1, the second unit's own `loaded_slot` 0 → `ace_feeding_slot` 4 (slot 5), and the first unit has no loaded
  slot. With `raw > 0` in `Printer._status_loaded_slot` it fails (the first unit claims its slot 2: `assert 1 is None`); with
  `>= 0` it passes. No code changed.

### Beta 11 acceptance — 2026-12-21, `clean/beta11` @ `fdaf7ce` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b10, 149 entities, three devices), Home Assistant
2026.12.3, the real Kobra S1 in cloud mode (`--cloud-only`), idle, `--actuate`, run twice: on a Python built on **OpenSSL
4.1.1** (Homebrew 3.14.11) and on OpenSSL 3.5.10 (uv 3.14.10). The library's tests on both. 16 mutations of the new library
code. Similarity (the new library files also against 2.x `anycubic-cloud-api` 0.4.42, which fixes the same finding) and the
secret scan. CI, including the library's OpenSSL 4 job.

- **D44, on the real broker.** On OpenSSL 4 the entry loads and cloud MQTT connects: light off/on and part fan 20 % → 0 work
  over the cloud, where Beta 10 on the same Python could not connect ("Hostname mismatch"). On OpenSSL 3 the same. Both runs:
  data, options, devices and the filament ledger unchanged, no entity id changed or added, **131 of 131 compared entities match
  live**. No TLS or certificate message in either log. Both logs end with one Home Assistant warning that a coordinator refresh
  was still running at shutdown: the harness stops Home Assistant about ten seconds after the last command, during the
  debounced refresh that command set off (every earlier refresh succeeded); harness timing, not a Beta 11 change.
- **Library tests:** 499 pass on OpenSSL 4.1.1 and on 3.5.6, and in CI on 3.13, 3.14 and the macOS OpenSSL 4 job. The connect
  test fails on OpenSSL 4 without the fix (the implementation team's run).
- **Mutations:** 14 of 16 caught at first. Survivors: removing the length check in `name_matches` (equivalent: the wildcard and
  exact branches compare label lists of equal length anyway), and not closing a refused socket (no packet could leave, but
  the socket stayed open): requested as B11-A1, done in anycubic-cloud-client@efa77ea (`test_d44_a_refused_socket_is_closed`),
  and that mutant is now caught on OpenSSL 3 and 4. The equivalent one stands.
- **B10-A1:** `test_b10_a1_the_second_unit_on_its_first_slot` fails with `> 0`, passes with `>= 0`. Closed.
- Similarity: the new library files (`broker_tls.py` and its tests) share at most 2 lines (imports) with the 2.x code, today's
  0.4.42 `helpers/tls.py` and its tests included; the library as a whole is unchanged (25 and 23: the Agora join fields and the
  function ids, accepted in September). The integration is unchanged (40/12/7). The secret scan found 0 hits in 201 files.
- **Clean room.** The implementation was a local subagent with a fresh context (only the brief in #21), barred from
  `~/Development` and every excluded path, working in its own folder; this machine holds checkouts of the excluded repositories,
  and the implementation team's log row says so. Its report lists everything it read outside its clones (paho-mqtt, CPython's
  `ssl.py`, `cryptography`, Homebrew metadata, a plain TLS probe of the broker); none is excluded.

**Result: Beta 11 accepted.** Merged anycubic-cloud-client #8 (`900eafb`), released as 0.1.6, and next #22 (`054d8f9`). The pins
are `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6.


## Beta 12 — the integration in five more languages (D45)

### D45. The integration is translated into German, Spanish, French, Dutch and Simplified Chinese
- **Source.** 3.0.0-beta.1 shipped "English only for now". 2.x and 3.0's own card and panel (FRONTEND.md §5.2) speak `de`,
  `es`, `fr`, `nl` and `zh-Hans`, so a user on one of those languages who moves from 2.x to 3.0 sees the integration's
  entity names, set-up and options screens, repairs, errors and actions fall back to English. A field report (#51) was written
  from a Spanish install. This blocks 3.0 becoming the stable release.
- **Expected:**
  - `translations/` holds `de.json`, `es.json`, `fr.json`, `nl.json` and `zh-Hans.json` next to `en.json`. Each has exactly the
    keys of `en.json` (no missing key, no extra key), and every string keeps exactly the placeholders of its English string
    (`{name}`-style, same names, same count). Markdown links and URLs in a string are kept, with only the link text translated.
    **Fixed in hass-anycubic-next@2daccbe** (742 strings in each of the five files, as in `en.json`) — tests
    `test_d45_the_languages_shipped` (en and the five, under codes Home Assistant's own language list has),
    `test_d45_exactly_the_english_keys[de|es|fr|nl|zh-Hans]`, `test_d45_placeholders_match_english[…]` (each string's `{name}`s
    counted, against its English string), `test_d45_links_names_and_units_kept[…]` (the four Markdown link targets of
    `token_expiring` kept in order; only "browser" and "re-authentication" translated).
  - The translations are made fresh from 3.0's own `en.json`: never taken from 2.x or from any excluded source. For standard
    words (Press, Start, Stop, temperature, duration and the like) use the terms Home Assistant itself uses in that language.
    Home Assistant core's translations may be read for that. The card's own strings in `frontend/src/localize/languages/`
    are 3.0's and may be read so the same thing is called the same in the card and the integration.
    **Done in hass-anycubic-next@2daccbe.** Each file was written from `en.json` alone, string by string, and generated by a
    script that walks `en.json` (kept outside the repository), so the key structure is `en.json`'s. Standard words follow Home
    Assistant core 2026.2.3's own translations in each language (the `homeassistant` package's `translations/` files: common
    flow and error strings such as "Access token", "Config entry", "Device", "Options", "Re-authentication"; sensor, button,
    update, camera and light names; PrusaLink's and OctoPrint's printer terms such as nozzle, heatbed, target temperature, job
    and print states), and Home Assistant's form of address (`du`, `tú`, `vous`, `je`). The card has no strings in these
    languages to align with: its `de`, `es`, `fr`, `nl` and `zh-Hans` files are `{}` at `b28b8d7` (QUESTIONS B12-Q1).
  - Product and model names are not translated (Anycubic, Kobra, ACE Pro, ACE 2 Pro, Slicer Next, LAN Mode where it names the
    printer's own setting as its screen shows it). Units stay as they are.
    **Fixed in hass-anycubic-next@2daccbe** — test `test_d45_links_names_and_units_kept[…]`: every string keeps at least as
    many of Anycubic, Slicer Next, Kobra 2, ACE, LAN Mode, MQTT, Home Assistant, YAML, the two region domains, the example
    address and °C, kWh, MWh, kg and % as its English string. "LAN Mode" is kept as a name everywhere, also in Chinese text;
    the printer's menu path "Settings → Network" stays as the screen shows it in English (QUESTIONS B12-Q2). "Secondary ACE"
    reads "second ACE" in each language, never "ACE 2", which would name the ACE 2 Pro (B12-Q4).
  - Updating changes no entity id, unique id, device, setting or stored history: existing entities keep their ids, which the
    registry holds. **Fact:** for `de`, `es`, `fr` and `nl` (not `zh-Hans`) Home Assistant builds a *new* entity's id from
    that language's name, so entities created after the update, or on a new install, in those languages get ids from the
    new translations, as they do from 2.x's; such ids may differ in wording from 2.x's, which is accepted. Names shown to
    a 2.x user may be worded differently from 2.x; names a user customised are untouched.
    **Already holds (the registry keeps ids; no code changed) — test `test_d45_german_install`:** with Home Assistant in
    German, a nozzle-temperature sensor registered before the update keeps `sensor.anycubic_kobra_s1_nozzle_temperature` and
    is named "Anycubic Kobra S1 Düsentemperatur"; a new light gets `light.anycubic_kobra_s1_druckerbeleuchtung` and a new
    job-state sensor `sensor.anycubic_kobra_s1_auftragsstatus`, as the Fact says. `test_d45_entity_names_are_distinct[…]`: no
    two entity names of one platform make the same id in any language, so a new entity never gets a `_2` id.
  - Hassfest and HACS validation pass with the new files.
    **Fixed in hass-anycubic-next@2daccbe and @29d1e91** — `.github/workflows/validate.yaml`: the `Hassfest` job (Home
    Assistant's own action, which checks a custom integration's `en.json` and `strings.json`); `Hassfest translation schema,
    every language`, which fetches hassfest at the installed Home Assistant's version and runs its translation schema over
    each language, as the `en.json` of a copy of the integration; and `HACS` (`hacs/action`), with its `topics` check
    ignored because the repository has no GitHub topics, a setting and not a file (QUESTIONS B12-Q3); the other nine HACS
    checks pass. Run locally first: the per-language schema caught a placeholder inside single quotes in the Dutch
    `file_list_unavailable`, fixed before the commit. `test_d45_values_follow_hassfests_rules[…]` checks the schema's value
    rules (no HTML, no leading or trailing space, no quoted or non-identifier placeholders, no references) in pytest too.
  - A new string added to `en.json` later is caught by a test until every language has it.
    **Fixed in hass-anycubic-next@2daccbe** — `test_d45_exactly_the_english_keys[…]` fails for each language while `en.json`
    has a key it lacks. Checked: with `entity.sensor.new_sensor.name` added to `en.json` only, all five cases fail ("de lacks
    ['entity.sensor.new_sensor.name']", and the same for es, fr, nl and zh-Hans); `test_d45_a_key_added_to_english_only_is_caught`
    keeps that check in the suite.
- Tests: for each language, the key set equals `en.json`'s and each string's placeholders equal its English string's; every
  file is valid JSON in Home Assistant's translation schema (hassfest in CI). A test that loads the integration with
  `language` set to `de` and checks one entity name, one config-flow title and one repair title come out in German.

  **Every case is in `tests/test_beta12.py` (hass-anycubic-next@2daccbe).** `test_d45_german_install` sets
  `hass.config.language` to `de` and sets up a LAN entry: the friendly names "Anycubic Kobra S1 Düsentemperatur" and
  "Anycubic Kobra S1 Druckerbeleuchtung"; the config flow's first step (`user`), whose title the frontend shows as "Wie soll
  Home Assistant den Drucker erreichen?"; the repair a cloud entry raises without the app credentials
  (`cloud_credentials_unavailable`), titled "Anycubic-Cloud-Funktionen sind nicht verfügbar"; and the error a cloud-only
  action raises on a LAN printer, "Die Aktion print_local_file braucht die Anycubic-Cloud, die ein Drucker im LAN Mode nicht
  nutzen kann." (Home Assistant raises service errors in English and the frontend translates them by key, so the error and
  the titles are read through `homeassistant.helpers.translation` in German.) Without `de.json` it fails on the first
  name. The suite passes locally (640, coverage 97.37 %, uv Python 3.13) and in CI on 3.13 and 3.14, with the three
  validation jobs.

### Beta 12 acceptance — 2026-12-22, `clean/beta12` @ `c6ee12b` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b11, 149 entities, three devices), Home Assistant
2026.12.3, the real Kobra S1 in cloud mode (`--cloud-only`), idle, `--actuate`, on OpenSSL 3.5.10. The five files compared
with the 2.x translations (the specification team may read them); a reading of random strings in each language; similarity
of the code and the secret scan; CI.

- **Upgrade.** The entry loads; data, options, devices and the filament ledger unchanged; no entity id changed or added;
  **131 of 131 compared entities match live**; light off/on and part fan 20 % → 0 work over the cloud. The same figures as
  Beta 11: translations change no stored data. (The harness runs Home Assistant in English; ids already in the registry keep
  their id in every language, and the German case of new ids is `test_d45_german_install`.)
- **Not copied from 2.x.** Strings identical to 2.x's are short labels, which two translations of the same English word
  share anyway: 162 in `de`, 118 in `es`, 156 in `fr`, 122 in `nl`, 151 in `zh-Hans`, of 742 each, and in `de` only 3 of
  30 characters or more. No sentence matches. The nearest long
  strings are one entity label repeated per slot, worded differently.
- **Quality.** Random strings in every language read naturally and use Home Assistant's terms; "LAN Mode" and the printer's
  menu path kept in English (B12-Q2), "second ACE" for the second unit (B12-Q4).
- **CI:** Hassfest, Hassfest's translation schema over every language, HACS (all ten checks since B12-Q3), Ruff, Mypy
  (strict), Pytest on 3.13 and 3.14 (640 tests, 97.37 %).
- Similarity: the integration is unchanged (40/12/7). The secret scan found 0 hits in the 12 changed files.
- **Clean room.** The implementation was a local subagent with a fresh context (only the brief in #23), barred from
  `~/Development` and every excluded path, in its own folder; its log row lists what it read outside its clone (Home
  Assistant's own translations and hassfest), none of it excluded.

**Result: Beta 12 accepted.** Merged next #24 (`0a5c263`). Open: the card in the same five languages (B12-Q1, D46).

## Beta 13 — the card in five more languages (D46)

### D46. The card and the panel are translated into German, Spanish, French, Dutch and Simplified Chinese
- **Source.** B12-Q1. Beta 12 translated the integration, but the card's and panel's own strings
  (`frontend/src/localize/languages/`) are English only: the `de`, `es`, `fr`, `nl` and `zh-Hans` files are `{}`, so a user on
  one of those languages sees the integration in their language and the card in English, side by side. FRONTEND §5.1 says
  all six are complete, which is not yet true. This blocks 3.0 becoming the stable release.
- **Expected:**
  - `de.json`, `es.json`, `fr.json`, `nl.json` and `zh-Hans.json` in `frontend/src/localize/languages/` each have exactly the
    keys of `en.json` (233 strings today; no missing key, no extra key) and every string keeps exactly the placeholders of its
    English string (`{name}`-style, same names, same count).
    **Fixed in hass-anycubic-next@fec0bfd** (233 strings in each of the five files, as in `en.json`) — tests in
    `frontend/tests/languages.test.ts`: `<lang> has exactly en.json's keys` (no missing or extra string, and the same
    objects, the six empty `cards` objects included), `<lang> keeps each string's placeholders` (each string's `{name}`s,
    sorted with repeats, against its English string; no empty string, no leading or trailing space) and `ships English and
    the five languages` (the six codes, and 233 English strings).
  - The keys under `card.monitored_stats` are stat values the card looks up by (FRONTEND §5.3) and stay as they are, spaces
    included; only their strings are translated.
    **Fixed in hass-anycubic-next@fec0bfd** — test `<lang> keeps the monitored_stats keys, spaces included`: the 24 keys in
    `en.json`'s order, a string for every stat in `ALL_STATS`, and that string translated.
  - The translations are made fresh from 3.0's own `en.json`: never taken from 2.x or from any excluded source. The same
    thing is called the same in the card and in the integration: 3.0's own `custom_components/anycubic_cloud/translations/`
    (Beta 12) are the reference for entity names, states, actions and settings, and Home Assistant core's translations may be
    read for standard words, as in D45. The same form of address as Beta 12 (`du`, `tú`, `vous`, `je`).
    **Done in hass-anycubic-next@fec0bfd.** Each file was written from `en.json` alone, string by string, as one table row per
    key with the five languages, and generated by a script that walks `en.json` (table and script kept outside the
    repository), so the structure is `en.json`'s and a string whose placeholders differ is refused. Entity, state, action and
    setting words follow 3.0's own `translations/` at `357d2d9`: nozzle and bed (Düse, Heizbett; boquilla, cama; buse,
    plateau; nozzle, printbed; 喷嘴, 热床), the part, auxiliary and enclosure fans, the job states, homing (referenzieren,
    llevar al origen, mettre à l'origine, homen, 归零), "Release motors", drying presets, slots and spools, the resin terms,
    the USB stick and cloud files, and the print and delete actions. Standard words follow Home Assistant core 2026.2.3's own
    translations (PrusaLink's printer terms; `update`'s "Update available" and "Up-to-date"; Lovelace's word for a dashboard
    in `es` and `zh-Hans`). Address: `du`, `tú`, `vous`, `je`, and `您` as in the integration's Chinese. The card's English
    "Colour box" is "ACE" in the five languages, the integration's name for the same unit (QUESTIONS B13-Q2), and in
    English too since @0f97e4b (B13-A1, below). Test
    `<lang> leaves no sentence in English`: no string of 12 or more characters is left as its English string.
  - A sentence that has a word filled in reads correctly in every language. Today `card.print_settings.confirm_message`
    ("Do you want to {action} the print?") is filled with `common.actions.pause`, `resume` or `cancel`, which are button
    labels. Where a language needs a different form of the word there, add keys (FRONTEND §5.3 allows new keys) instead of
    shipping a sentence that reads wrong; English shows the same text as today.
    **Fixed in hass-anycubic-next@fec0bfd** — `confirmMessage(language, verb)` in `frontend/src/localize/index.ts` builds the
    sentence and the dialog calls it. `common.actions.pause`, `resume` and `cancel` fill only this sentence (the buttons are
    `card.controls.*` and `card.print_settings.print_*`) and are already the lowercase verbs in English, so each language's
    three hold the form its own sentence takes and no key was needed (B13-Q1): "Möchtest du den Druck pausieren?",
    "¿Quieres pausar la impresión?", "Voulez-vous mettre en pause l'impression ?", "Wil je de printtaak pauzeren?",
    "您要暂停打印吗？", and the same with fortsetzen/abbrechen, reanudar/cancelar, reprendre/annuler, hervatten/annuleren,
    继续/取消. English shows the same text as before. Tests `reads correctly in <lang>` (the 18 sentences, English included,
    word for word), `<lang>: filled with pause, resume and cancel, no { and no English word` (no brace; the language's own
    verb in it; none of the English sentence's words — do, you, want, to, the, print, pause, resume, cancel — except French
    "pause", which is French too), and `follows the region to its base language`.
  - Product and model names are not translated (Anycubic, Kobra, ACE Pro, ACE 2 Pro, Slicer Next, LAN Mode where it names
    the printer's own setting). Units stay as they are. The second unit is "second ACE", never "ACE 2", as in D45.
    **Fixed in hass-anycubic-next@fec0bfd** — test `<lang> keeps product names and units`: every string keeps at least as many
    of Anycubic, °C, %, X+, X−, Y+, Y− and 3D as its English string, and none contains "ACE 2". The card has no "Secondary
    ACE" string; "ACE" stays a name everywhere. "min" stays "min" except in Chinese, which writes 分钟 (B13-Q4, answered: right).
  - The lookup is unchanged (FRONTEND §5.2): the exact language, then its base language, then English, per key. So `de-CH`
    now shows German, and a key missing from a language still falls back to English.
    **Already holds (the lookup is not changed)** — tests `gives a region its base language` (`de-CH` German, `fr-CA`
    French, `es-419` Spanish, placeholders filled in `nl` and `zh-Hans`; `zh-Hant`, with no strings and no `zh` base, English)
    and `still gives English for a key a language lacks` (with `common.actions.refresh` taken out of `de` during the test,
    `de` and `de-CH` show "Refresh" and the other keys stay German). `misc.test.ts` now expects "Ja" for `de-CH` and
    "Plateau (cible)" for `fr`.
  - Nothing a user stored changes: card configurations, dashboards, entity ids and the integration's data are untouched.
    **Already holds** — only string values, one helper (`confirmMessage`) and the dialog's call to it changed in
    `frontend/src/`; no card option, stat value, entity, service or stored data. The integration changed only its
    `manifest.json` version; pytest passes unchanged (640).
  - FRONTEND §5.1 states what is true, and the comment in `frontend/src/localize/index.ts` saying only English is written goes.
    **Done in hass-anycubic-next@fec0bfd** — §5.1 says each language has all of `en.json`'s keys (233 at 3.0.0b13) with their
    placeholders, kept by `languages.test.ts`, and that 3.0 translates from scratch (its "to verify" note on reusing 2.x is
    answered). The `index.ts` comment now says all six are complete, with English per key as the fallback;
    `frontend/README.md`'s localize row likewise.
  - The frontend's version is raised (`frontend/package.json` and `frontend/python/pyproject.toml`, the next 1.0.0 beta), and
    the integration's to `3.0.0b13`; the README's language line says the card is translated too.
    **Done in hass-anycubic-next@fec0bfd** — `frontend/package.json` and `frontend/package-lock.json` (its two own version
    fields) `1.0.0-beta.6`; `frontend/python/pyproject.toml`, `anycubic_cloud_frontend/__init__.py`, `test_package.py` and
    `frontend/README.md` `1.0.0b6`; `manifest.json` `3.0.0b13`; README `3.0.0-beta.13`, its language line naming the
    dashboard card and side panel too.
- Tests (vitest, in `frontend/tests/`): for each language, the key set equals `en.json`'s and each string's placeholders
  equal its English string's; a key added to `en.json` alone makes those fail until every language has it; the
  `monitored_stats` keys are the same in every language; the confirmation sentence filled with each of pause, resume and
  cancel, in each language, contains no `{` and no English word; `localize("de-CH", …)` gives German and a missing key still
  gives English. The existing tests that expected English for `de-CH` and `fr` change to the translated text. The frontend CI
  (lint, type-check, unit tests, build, the Python package check) and the integration's CI pass.

  **Every case is in `frontend/tests/languages.test.ts` (hass-anycubic-next@fec0bfd),** 41 tests; vitest 122 passed (81
  before). Checked by breaking it: with the Dutch `common.actions.pause` set to "pause" and one Dutch sentence left in
  English, three tests fail (`nl leaves no sentence in English`, `reads correctly in nl`, `nl: filled with … no English
  word`); `catches a key added to en.json alone, and a changed placeholder` keeps the en-only key check in the suite (each
  language reports "missing card.new_label"). Run locally on Node 26.15 and npm 12.2 in `frontend/`: `npm ci`, `npm run lint`,
  `npm run typecheck`, `npm test`, `npm run build`, then the wheel built and `test_package.py` (3) passed; Ruff, Mypy (strict)
  and pytest (640, coverage 97.37 %, uv Python 3.13) as `tests.yaml` runs them. CI on PR #26 at `160eca3`: Frontend `build`
  (lint, type-check, unit tests, bundles, the Python package check), Ruff, Mypy (strict), Pytest on 3.13 and 3.14, Hassfest,
  Hassfest's translation schema over every language and HACS all pass.
- The specification team builds the bundles from the merged commit for the release (`npm run build`), as for every beta;
  the implementation team doesn't commit build output.
  **Holds** — `frontend/dist/` and the Python package's `_build.py` and `dist/` are ignored by `frontend/.gitignore`; the
  bundles were built locally to check, and not committed.
- **B13-A1 (acceptance request, PR #26). The English card says "ACE", not "Colour box".**
  **Fixed in hass-anycubic-next@0f97e4b** — `en.json`: `panels.main.groups.ace` "ACE", the panel's `ace_fw_version` "ACE
  firmware" and `ace_fw_update_available` "ACE update", `panels.print.slots` "ACE slots, one per colour in the file (for
  example 1, 2)", `card.configure.options.printer_art.kobra_s1_combo` "Enclosed with ACE" (the integration's "ACE", in the
  card's sentence case); the five other languages already said ACE and are unchanged. Test `English says ACE, never colour
  box (B13-A1)` in `languages.test.ts`: no English string matches `colou?r box` (any case), and the five strings read as
  above. No existing test expected the old text. The comment in `print-page.ts` says ACE too.
- **B13-A2 (acceptance request, PR #26). Slot numbers typed on a Chinese keyboard are accepted.**
  **Fixed in hass-anycubic-next@0f97e4b** — `parseSlots` (`frontend/src/panel/print-page.ts`) splits on the full-width comma
  "，", the full-width semicolon "；" and the enumeration comma "、" as on spaces, "," and ";"; anything that is not a whole
  number of 1 or more is still refused. Test `accepts the separators of a Chinese keyboard (B13-A2)` in `panel.test.ts`:
  "1，2", "1；2" and "1、2" give `[1, 2]`, "1, 2，3" gives `[1, 2, 3]`, repeated separators are one, "1，a" and "1。2" are
  refused; it fails with the old pattern. The Chinese `panels.print.slots_invalid` now reads "槽位必须是以逗号分隔的整数，全角或半角逗号均可。"
  (commas of either width), no longer asking for English commas. vitest 124 passed (`languages.test.ts` 42, `panel.test.ts`
  9); lint, type-check and build pass; Ruff, Mypy and pytest (640, 97.37 %) unchanged.

### Beta 13 acceptance — 2026-12-22, `clean/beta13` @ `bac474b` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b12), Home Assistant 2026.12.3, the real Kobra S1
in cloud mode (`--cloud-only`), idle, with `--actuate`; then twice more with the bundles built from `bac474b` served from
`www/` and the panel and card photographed in WebKit with the browser set to German (`de-DE`) and to Chinese (`zh-CN`). The
five card files compared with the 2.x card's and integration's translations (the specification team may read them), and the
changed TypeScript with the 2.x card's source. Eight mutations of the frontend. The secret scan; CI.

- **Upgrade.** All three runs: the entry loads; data, options, devices and the filament ledger unchanged; no entity id
  changed or added; **131 of 131 compared entities match live**; light off/on and part fan 20 % → 0 work over the cloud. The
  same figures as Beta 12: the card's strings change no stored data. The first run's log ends with the harness-timing
  warning described at Beta 11.
- **The card in German and Chinese.** The card and the whole panel show the language: in German "Fertig", "Schicht 190 von
  190", "Verstrichene Zeit", "Düse", "Heizbett", "Restzeit", "Bauteillüfter", "Trocknung"; in Chinese the panel's tabs, the
  device and ACE boxes, the stats, the card examples and their headings. No English left but product names and the YAML
  examples. (The German card writes `25.00°C` with a point: number formatting, not a string; not this beta's.)
- **Not copied from 2.x.** Strings identical to 2.x's card or integration strings are short labels ("Druckeinstellungen",
  "Temperatureinheit", "Speichern", "Reprendre", "打印设置"): 57 in `de`, 53 in `es`, 57 in `fr`, 60 in `nl`, 61 in `zh-Hans`, of
  233, a third of them also 3.0's own Beta 12 words; none is a sentence. The changed TypeScript shares at most 3 lines (generic
  CSS) with the 2.x card's source.
- **Mutations: 8 of 8 caught** — a German key removed, a French placeholder renamed, "Colour box" back in English, German
  dropped from the lookup, a Dutch confirmation verb in English, and each of "，", "；" and "、" removed from `parseSlots`.
- **B13-A1 and B13-A2:** done in `0f97e4b` (English says "ACE"; `parseSlots` takes the full-width separators). B13-Q1–Q4
  answered.
- **CI:** the frontend build (lint, type-check, 124 unit tests, bundles, the Python package check), Hassfest, the translation
  schema over every language, HACS, Ruff, Mypy (strict), Pytest on 3.13 and 3.14 (640). The secret scan found 0 hits in the
  24 changed files.
- **Clean room.** The implementation was a local subagent with a fresh context (only the brief in #25 and the answers on
  PR #26), barred from `~/Development` and every excluded path, in its own folder; its log row lists what it read outside its
  clone (Home Assistant's own translations), none of it excluded.

**Result: Beta 13 accepted.** Merged next #26 (`2ea350c`).

## Maintenance — the frontend's development dependencies (M1)

### M1. No known vulnerability in the frontend's build and test tools
- **Source.** GitHub's Dependabot reports 21 open alerts, all in `frontend/package-lock.json` and all in development
  dependencies (build, lint and test tools): vite, vitest, @vitest/mocker, tinypool, cross-spawn, terser,
  serialize-javascript (through @rollup/plugin-terser), minimatch, source-map-js and typescript-eslint. The shipped card
  bundle's only runtime dependencies, `lit` and `@mdi/js`, have none. `npm audit` fixes most within the present ranges;
  vitest (to 5) and @rollup/plugin-terser (to 1.1) need a major version.
- **Expected:**
  - `npm audit` in `frontend/` reports no vulnerability, and after the PR is merged Dependabot shows no open alert for
    this repository.
    **Fixed in hass-anycubic-next@8ec21b4** — `npm audit` in `frontend/` reported 17 vulnerabilities (4 critical, 2 high, 11
    moderate: vite, vitest, @vitest/mocker, tinypool, cross-spawn, terser, serialize-javascript, @rollup/plugin-terser,
    minimatch, semver, source-map-js and typescript-eslint with its five packages) and now reports 0. `npm audit fix` made the
    in-range fixes in the lockfile (cross-spawn 7.0.6 → 7.1.2, source-map-js 1.2.1 → 1.3.0, terser 5.51.2 → 5.51.4, semver
    7.8.5 → 7.8.6, minimatch 10.2.6 → 11.0.19 under typescript-estree, typescript-eslint 8.70.1 → 8.76.0, vite out of
    7.0.0–7.3.7); `package.json` raises `vitest` `^3.2.7` → `^5.1.2` (tinypool and @vitest/mocker with it; vite is now a
    required peer of vitest, which npm installs: 7.3.6 → 8.4.4) and `@rollup/plugin-terser` `^0.4.4` → `^1.1.0`
    (serialize-javascript 6.0.2 → 7.1.5). Dependabot's alerts close when this is on `main`; to check after the merge.
  - Only `frontend/package.json` and `frontend/package-lock.json` change, plus whatever configuration or test code the
    new major versions require; no source in `frontend/src/` changes behaviour, and no translation changes.
    **Holds (hass-anycubic-next@8ec21b4)** — the commit changes `frontend/package.json` (the two ranges) and
    `frontend/package-lock.json` only. The new majors needed no change to `vitest.config.ts`, `rollup.config.mjs` or any
    test: vitest 4's and 5's breaking changes (pools and tinypool, workspace, default `exclude`, mocks, `clearMocks`,
    browser mode, benchmarks, removed entry points) don't touch what this suite uses (`describe`, `it`, `expect`,
    `beforeEach`/`afterEach`, fake timers and `setSystemTime`, `test.include`, `environment: "node"`, `define`), and
    @rollup/plugin-terser 1.0 only raised serialize-javascript to 7 and Node to 20, with the same options. Nothing in
    `frontend/src/` or `languages/` changed.
    **Then, with the answers to M1-Q1–Q3 (hass-anycubic-next@2c7a629)** — `package.json` and the lockfile's root say
    `"engines": { "node": "^22.13.0 || ^24.0.0 || >=26.0.0" }` (M1-Q1, the range vitest 5.1.2 and `eslint-visitor-keys` 5.0.1
    need together), list `"vite": "^8.4.4"` (M1-Q2, the version already installed; the lockfile drops the `peer` flag from
    vite and its dependencies and changes no version) and raise `typescript-eslint` to `^8.76.0` (M1-Q3, the version the
    lockfile already had). `npm ci`, `npm audit` (0), lint, type-check, 124 tests, the build and the Python package check
    (3) pass again, both bundles byte for byte as before and all 1 398 strings in the card bundle.
  - The built card and panel are unchanged in behaviour: lint, type-check, every unit test and the build pass, and the
    bundles' runtime dependencies stay `lit` and `@mdi/js` at their present versions unless a fix needs otherwise.
    **Holds (hass-anycubic-next@8ec21b4)** — `npm ci`, `npm audit` (0), `npm run lint`, `npm run typecheck`, `npm test` and
    `npm run build` pass, then the wheel built and `test_package.py` (3) passed, as `frontend.yaml` runs them. vitest: 124
    passed before (3.2.7) and 124 after (5.1.2), the same tests by file and name. `dist/anycubic-card.js` (148 752 bytes,
    hash `b60a9258`) and `dist/entrypoint.5fe7dd69.js` (161 636 bytes) are byte for byte the same as before: size difference
    0. All 1 398 strings of `frontend/src/localize/languages/*.json` (233 in each of the six) are in the card bundle, and in
    the panel bundle, before and after. `lit` 3.3.3 and `@mdi/js` 7.4.47, and every runtime entry of the lockfile
    (`lit-element` 4.2.2, `lit-html` 3.3.3, `@lit/reactive-element` 2.1.2, `@lit-labs/ssr-dom-shim` 1.6.0,
    `@types/trusted-types` 2.0.7), are unchanged.
  - The frontend's version is not raised for this (no user-visible change); it ships with the next beta.
    **Holds (hass-anycubic-next@8ec21b4)** — `frontend/package.json` and `package-lock.json` stay `1.0.0-beta.6`, and
    `python/pyproject.toml` `1.0.0b6`; `build.json` is unchanged.
- Tests: the existing suite, unchanged in what it checks; any test touched for the new vitest says why in its commit.

  **No test touched (hass-anycubic-next@8ec21b4).** vitest 124 passed on 3.2.7 and on 5.1.2. Run locally on Node 26.15 and npm
  12.2; CI runs Node 22, which vitest 5 needs at 22.12 or later (QUESTIONS M1-Q1). CI on PR #29 at `6469bcb`: Frontend
  `build` on Node 22.24 (`npm ci` with 0 vulnerabilities, lint, type-check, 124 unit tests, bundles, the Python package
  check), Ruff, Mypy (strict), Pytest on 3.13 and 3.14, Hassfest, Hassfest's translation schema over every language and HACS
  all pass.

## Beta 14 — numbers in the user's number format (D47)

### D47. The card and the panel write numbers the way the user's Home Assistant does
- **Source.** Beta 13 acceptance, photographed in German: the card shows the nozzle at `25.00°C`, with a decimal point,
  where German writes `25,00 °C` and Home Assistant's own cards show a comma. The card and panel format numbers themselves
  with a fixed point, whatever the language: temperatures (`formatTemperature`), the progress and drying percentages, nozzle
  wear (`formatPercent`), a cost without a currency (`formatMoney`), and any other number they write out.
- **Expected:**
  - Every number the card and the panel write out follows the user's **number format** setting in their Home Assistant
    profile (`hass.locale.number_format`): the default, "language", follows the display language (German, Spanish,
    French and Dutch write a decimal comma; English and Chinese a point); "system" follows the browser's; "comma_decimal"
    writes `1,234.5`, "decimal_comma" `1.234,5`, "space_comma" `1 234,5`, and "none" `1234.5`. Where `hass.locale` or its
    `number_format` is missing (an older Home Assistant), the display language decides.
    **Fixed in hass-anycubic-next@93b8889** — `frontend/src/lib/number.ts`: `numberLocale(hass)` takes
    `hass.locale.language` (else `hass.language`) and `hass.locale.number_format`; `localesFor()` maps "language" (and a
    missing or unknown value) to the display language, "system" to the browser's locale, "comma_decimal" to en-US,
    "decimal_comma" to German, "space_comma" to French and "none" to en-US without grouping, as Home Assistant's own
    frontend does; it also takes Home Assistant's seventh value, "quote_decimal" (`1'234.5`, Swiss German; QUESTIONS
    B14-Q1). A language Intl refuses falls back to English. `HomeAssistant['locale']` in `frontend/src/ha/types.ts` gains
    an optional `number_format`. German, Spanish, French and Dutch write a comma (`25,00°C`), English and Chinese a point
    (`25.00°C`). Tests in `frontend/tests/number.test.ts`: `shows 25,00°C in German and 25.00°C in English` (and French,
    Chinese, the bed at `60,46°C`), `follows the profile's number format over the language`, `<setting> (<language>)
    writes …` for each value with 1234.5, `system follows the browser's own locale`, `a missing locale, a missing
    setting or an unknown one follow the language`, `follows the language when locale or its number_format is missing
    (older Home Assistant)`.
  - The number of decimals shown is unchanged (two where the card shows two today, none with `round`), and so is the
    rounding. Grouping of thousands follows the same setting. Units stay where they are today (`°C`, `°F`, `%`, `g`).
    **Fixed in hass-anycubic-next@93b8889** — `formatNumber(value, locale, maxDecimals, minDecimals)` rounds with
    `value.toFixed(maxDecimals)` first and only then writes the result with Intl, so every digit is the one the card
    showed before; the `round` paths keep their `Math.round`. Temperatures two decimals (none with `round`), progress up to
    two with trailing zeros dropped (whole with `round`), nozzle wear one, the panel's drying share two, money without a currency
    two, grams none. One difference: a value that rounds to zero no longer shows a minus sign (`-0.00°C` was possible; now
    `0,00°C`). Grouping comes from the same Intl locale (`1.234 g` in German, `1,234 g` in English, `1234 g` with "none").
    Units are appended as before, with no new space. Tests: `rounds exactly as toFixed did, for every number of decimals
    the card shows` (213 values, 0–2 decimals, ties and negatives included, against `toFixed`), `keeps the round option's
    Math.round` (`-2.5` → `-2°C`), `never writes a negative zero`, `grams group thousands as the setting says`, `the
    progress beside the bar`, `shows 25°C with round, in every language`, `converts to °F as before`.
  - Unchanged: what a user types into a field (print settings, drying, spool weight and price) is read as it is today, a
    value sent to Home Assistant is a plain number, and the YAML examples in the panel stay YAML. Cost with a currency
    already goes through the language's currency format and keeps doing so, now with the same separator choice.
    **Fixed in hass-anycubic-next@93b8889** — no input, service call or YAML changed: the print-settings fields
    still show and send the plain state, the service data is still `Math.round(Number(...))`, `aria-valuenow` and bar
    widths stay plain numbers, and the panel's YAML is untouched. `formatMoney` now calls `formatCurrency`, Intl's currency
    format in the locale the setting chooses (`3,50 €` in German, `€3.50` in English; with "comma_decimal" `€1,234.50`,
    which moves the symbol too, as in Home Assistant: QUESTIONS B14-Q2); a code Intl refuses still gives two decimals and
    the code (`3,50 NOT A CODE`). Tests `a cost with a currency keeps Intl's currency format, with the same separator
    choice`, `a cost without a currency in German uses a comma`. Text states stay text: the Project stat shows a job named
    `1234.5` as it is (test `stats from numeric states, and text states left alone`).
  - One formatter does it, used everywhere a number is written out, so no fixed-point number is left in what the card
    and panel show.
    **Fixed in hass-anycubic-next@93b8889** — every number goes through `src/lib/number.ts`: `formatTemperature`,
    `formatPercent`, `formatMoney`, `formatGrams`, `formatDuration` and a new `formatProgress` in `src/lib/format.ts`
    take the locale; in `card.ts` the temperatures, the progress and its "layer {current} of {total}", Elapsed and
    Remaining, Layer, Fan Speed, Dry Time's minutes, On/Off/Bottom Time, Model Height, Bottom Layers, Z Up Height, Z Up
    and Z Down Speed (numeric states keep the decimals they were sent with, `formatGiven`), and the insights (money,
    grams, nozzle wear); in `dialogs.ts` the drying presets' minutes and temperature; in `panel/main-page.ts` the drying
    progress (`dryingProgressText`, `1h 30m (25,00%)`); and, since @5995e38, the move pad's step chips (B14-A1, below).
    Left as written: slot and preset numbers, which are whole numbers (B14-Q3), and clock times (B14-Q4). The guard: an
    ESLint rule in `frontend/eslint.config.mjs` (`no-restricted-properties`) refuses `toFixed`, `toPrecision`,
    `toLocaleString` and `Intl.NumberFormat` in `src/` outside `number.ts`, and test `no toFixed, toPrecision,
    toLocaleString or Intl.NumberFormat outside src/lib/number.ts` scans every source file (Vite's glob import) for the
    same; with the panel's old `pct.toFixed(2)` put back, lint and two tests fail.
  - The frontend's version is raised to the next 1.0.0 beta and the integration's to `3.0.0b14`.
    **Done in hass-anycubic-next@93b8889** — `frontend/package.json` and `frontend/package-lock.json` (its two own
    version fields) `1.0.0-beta.7`; `frontend/python/pyproject.toml`, `anycubic_cloud_frontend/__init__.py`,
    `test_package.py` and `frontend/README.md` `1.0.0b7`; `manifest.json` `3.0.0b14`; README `3.0.0-beta.14`. No
    dependency version changed: rebased onto M1 (`main` @ `4b12ecb`), the lockfile is main's tree with only its two own
    version fields changed, and `npm audit` reports 0 vulnerabilities.
- Tests (vitest): the nozzle at 25 °C shows `25,00°C` in German and `25.00°C` in English; `25°C` with `round`; each
  `number_format` value gives the separators above for a value such as 1234.5; a missing `locale` follows the language;
  a percentage and a cost without a currency in German use a comma; no `toFixed` result reaches the output unformatted
  (a test, or a lint rule, that fails if one is added). The card's existing tests keep passing, adjusted only where they
  pinned an English-format string under another language.

  **Every case is in `frontend/tests/number.test.ts` (hass-anycubic-next@93b8889, the chips @5995e38),** 38 tests;
  vitest 162 passed (124 before). The card's own `statValue`, `renderProgress` and `renderInsights`, the drying dialog's `render` and the panel's
  `dryingProgressText` are run with a German, English, French and Chinese `hass`, so the card's output is checked, not
  only the helpers. No existing test needed a change: none pinned an English number under another language, and with no
  locale the helpers write English (a value of 1000 or more is now grouped there too, `1,234 g`, as the setting says).
  Run locally on Node 26.15 and npm 12.2 in `frontend/`, after the rebase onto M1 (vitest 5): `npm ci`, `npm audit`
  (0 vulnerabilities), `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`, then the wheel built and
  `test_package.py` (3) passed; Ruff, Mypy (strict) and pytest (640, coverage
  97.37 %, uv Python 3.13) as `tests.yaml` runs them. Build output not committed. CI on PR #30 at `8b64398`
  (rebased onto M1, B14-A1 included): Frontend `build` (lint, type-check, 162 unit tests, bundles, the Python package
  check), Ruff, Mypy (strict), Pytest on 3.13 and 3.14, Hassfest, Hassfest's translation schema over every language and
  HACS all pass.
- **B14-A1 (acceptance request, PR #30). The move pad's step chips follow the number format.**
  **Fixed in hass-anycubic-next@5995e38** — each chip's label is the `axis_step` option through `formatLeadingNumber()`
  in `src/lib/number.ts`: the number at its start in the user's format, the rest as it is (`0,1 mm` and `1.500 mm` in
  German, `0.1 mm` and `1,500 mm` in English; a label that does not start with a number is unchanged). The click still
  calls `select.select_option` with the select's own option. Test `the move pad's step chips show the number format and
  send the option unchanged (B14-A1)`: the card's rendered chips read `0,1 mm`, `1 mm`, `15 mm`, `1.500 mm` in German and
  `0.1 mm`, `1 mm`, `15 mm`, `1,500 mm` in English, and clicking each sends `0.1 mm`, `1 mm`, `15 mm`, `1500 mm` exactly in
  both; it fails with the label left raw, and with the formatted label sent. Test `a label that starts with a number`.

### M1 acceptance — 2026-12-22, `clean/m1` @ `7c37444`

**Method.** A clean `npm ci` of the branch's `frontend/` on Node 26.15, `npm audit`, the unit tests and the build; the bundles
compared with Beta 13's. The diff read for scope; CI.

- `npm audit`: 0 vulnerabilities (17 before; Dependabot counted 21 alerts).
- 124 unit tests pass, the same tests as before.
- **The bundles are byte for byte Beta 13's** (`anycubic-card.js` and `entrypoint.5fe7dd69.js`, same SHA-256): nothing a user
  runs changes.
- Scope: only `frontend/package.json`, `frontend/package-lock.json` and the docs. M1-Q1–Q3 answered and done (`2c7a629`):
  the true Node range in `engines`, `vite` listed, `typescript-eslint` at `^8.76.0`.
- CI: all 8 checks pass.

**Result: M1 accepted.** Merged next #29. It ships with Beta 14.

### Beta 14 acceptance — 2026-12-22, `clean/beta14` @ `ef8ce81` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b13), Home Assistant 2026.12.3, the real Kobra S1
in cloud mode (`--cloud-only`), idle, with `--actuate`, the bundles built from `ef8ce81` served from `www/`, and the panel and
card photographed in WebKit with the browser in German. A clean `npm ci`, `npm audit`, the unit tests and the build. Six
mutations of the formatter. The changed TypeScript compared with the 2.x card's source; the secret scan; CI.

- **D47 on screen.** The same test card that showed `25.00°C` at Beta 13 shows **`Düse 25,00°C`** and `Heizbett 21,00°C`; the
  panel (with `round`) shows `25°C`. Layer, clock and duration as before.
- **Upgrade.** The entry loads; data, options, devices and the filament ledger unchanged; no entity id changed or added;
  **131 of 131 compared entities match live**; light off/on and part fan 20 % → 0 work over the cloud.
- **Mutations: 6 of 6 caught** — `decimal_comma` written as English, grouping kept under `none`, a missing format ignoring the
  language, decimals dropped, a cost without currency losing its decimals, `quote_decimal` following the language; with the
  implementation team's checks of the `toFixed` guard and of the step chips (label raw; formatted label sent).
- **B14-A1** done in `5995e38`: the move pad's step labels read `0,1 mm` in German, the value sent is unchanged. B14-Q1–Q4
  answered; FRONTEND §4.1 updated by the specification team (`d0cc448`).
- `npm audit`: 0 vulnerabilities after the rebase onto M1. 162 unit tests (124 before); CI: all 8 checks pass.
- Similarity: the changed TypeScript shares at most 4 lines (generic CSS already in `card.ts`) with the 2.x card's source.
  The formatter follows Home Assistant's own frontend's behaviour (`format_number.ts`, Apache-2.0, read for behaviour
  only, as the implementation team's log row says). The secret scan found 0 hits in the 19 changed files.
- **Clean room.** A local subagent with a fresh context (#28 and the answers on PR #30), barred from `~/Development` and every
  excluded path, in its own folder; its log row lists what it read outside its clone, none of it excluded.

**Result: Beta 14 accepted.** Merged next #30. It also carries M1.


## Beta 15 — a report from 3.0.0-beta.14 (D48)

### D48. A box is found by its place in the list, whatever its id
- **Source.** hass-anycubic #64 (Kobra X, machine type 20030, firmware 2.0.3.0, cloud with a Slicer token, upgraded from
  2.x to 3.0.0-beta.14). The printer has one box: `id: -1`, `model_id` 40002, `status` 1, `loaded_slot` 3, four slots of
  PLA+ each in status 5. The cloud record's `multi_color_box` and the integration's own state (diagnostics
  `printers[0].printer.state.ace_boxes`) both hold it, with `id: -1`. Yet `ace_spools` reads `inactive` with
  `spool_info: []` and `box_info: null`; `ace_loaded_slot`, the four `ace_slot_N`, `…_filament_remaining` and
  `…_filament_remaining_percent` sensors are unavailable; and during a job at 66 % the forecast is `null`, so
  `job_filament_required`, `job_filament_shortfall` and `filament_insufficient_for_job` are unavailable. On 2.x the same
  printer showed `ace_spools` `active` with `box_id: -1` in `box_info`. The ACE device is named `<printer> ACE`, where 2.x
  named it `<printer> Feeder`, so its entities read `… ACE ACE Spools`.
  The cause: the first ACE is looked up as the box whose `id` is 0, else the box at position 0 **only if that box has no
  id**. A box with id `-1` is neither.
- **Expected:**
  - The first ACE (the `ace_…` entities and `Device.ACE1`) is the **first box in the printer's box list**, and the second
    ACE (`secondary_…`, `Device.ACE2`) the second, in the order the printer and the cloud list them. A box's `id` is a label
    the printer and the cloud give it. Any id is valid: `-1`, `0`, `1`, a number not yet seen, or none. An id never decides
    which entities a box feeds. With one box whose id is `-1`, every `ace_…` entity shows that box exactly as a box with id 0
    would.
    **Fixed in hass-anycubic-next@28f38ab** — `Printer.ace_box` is the box at that place in `state.ace_boxes` (it was the box whose `id` equals the
    place, else that place only for a box without an id). Tests `test_d48_the_64_box_is_the_first_ace`,
    `test_d48_two_boxes_minus_1_and_0_feed_their_entities`, `test_d48_two_boxes_minus_1_and_0_map_by_place`.
  - A report or record that names a box by id (a pushed `multiColorBox` report, a drying report, a polled record or
    printer-list row, an ACE firmware record) updates the box that already has that id. A box with an id not yet known is
    added after the known ones, as today. Where boxes have no ids, or two boxes share one, position decides. Every per-box
    lookup uses the same position: state, slots, the cloud's slot records, drying, firmware and its progress, the
    remembered feeding slot, the loaded-slot fallback (B15, D43, first ACE only), the forecast and the ledger. So the first
    box's firmware and drying entities show the first box whatever its id.
    **Fixed in hass-anycubic-next@28f38ab** — one lookup for what names a box by id, `model.place_of_id` (`Printer.box_place`): the one known
    box carrying that id, else the place the report or record gives. Pushed `multiColorBox` reports are merged by
    `anycubic-lan`'s `PrinterState.apply` by id, as before. `_merged_units` (the record and the printer-list row)
    merges both the boxes and the cloud's unit list by id, and by place where ids cannot tell (none, or shared);
    known boxes without ids are still replaced whole (D37). By place now: the remembered feeding slot
    (`Printer.fed_slots`), the B15/D43 fallback, the slots across units, the cloud's unit and slot records
    (`Printer.cloud_unit`: the record with the box's id, else the one at its place; `CloudData.ace_unit` reads
    by place), the ACE firmware entries and their progress (`Printer.ace_firmware_place`,
    `Printer.ace_firmware_record`, `CloudData.ace_firmware`, the update entities), so the forecast and the ledger
    too. D12's memory of a box's own `loaded_slot` stays keyed by id (it matches a record to the report), and a
    new slot a box reports retires the feed of the box with that id. The Kobra X feed mapping (D30) reads box 0
    and `unit_no` U as places. Tests in `tests/test_beta15.py`: `test_d48_a_report_naming_id_minus_1_updates_that_box`,
    `test_d48_two_boxes_minus_1_and_0_map_by_place`, `test_d48_the_printer_list_row_matches_by_id_in_any_order`,
    `test_d48_firmware_progress_by_place`, `test_d48_the_64_firmware_progress`,
    `test_d48_boxes_sharing_an_id_or_without_one_go_by_place`, `test_d48_a_box_the_cloud_does_not_list_has_no_record`,
    `test_d48_two_records_with_the_box_id_go_by_place`, `test_d48_no_firmware_entry_without_a_record`. The
    firmware topic's box number is read as a place (QUESTIONS B15-Q2); boxes without ids: B15-Q3.
  - Orders are unchanged: drying, stop drying, feed, retract, auto-refill and slot settings name the box by its **position**
    (0 for the first ACE, 1 for the second), as they do today and as 2.x did. The services' `box_id` field is unchanged.
    **Already holds, kept by the fix** (hass-anycubic-next@28f38ab) — orders take the place; tests
    `test_d48_orders_name_the_first_box_0` (cloud: drying start and stop, retract by button and by the
    `multi_color_box_filament_retract` action, auto-refill; and the ACE firmware order in
    `test_d48_the_64_firmware_progress`), `test_d48_lan_orders_name_the_first_box_0` (LAN: stop drying,
    auto-refill, `"id": 0`).
  - On a Kobra X (model id 20030) the **first box's device is always `<printer> Feeder`, model `Built-in feeder`**, also
    when it is the printer's only box (2.x named it so with one box too), and a second box's device is `<printer> <model>`
    with no " 2". Only the device's name and model change. Its identifiers, the entities' unique ids and their entity ids do
    not. How filament changes are matched to a box and slot does **not** change for a one-box Kobra X: D4's untagged
    `channel_no` still names a slot of its only box. The D30 rules for a feed step's box still apply only with more than one
    box.
    **Fixed in hass-anycubic-next@28f38ab** — `device_fields` names the first box `<printer> Feeder` / `Built-in feeder` on every Kobra X
    (`Printer.names_feeder_box`); `box_and_slot_for_feed` still uses `has_feeder_box` (more than one box), so a
    one-box Kobra X matches feeds as before. A new install's entity ids follow the device's name (`…_feeder_…`, as
    2.x and a two-box Kobra X); a registered entity keeps its own (QUESTIONS B15-Q1, answered). The three one-box
    Kobra X tests in `tests/test_beta3.py` read their box's entities by those ids now (approved with B15-Q1; nothing
    else in them changed). Tests `test_d48_the_64_device_is_the_feeder`, `test_d48_a_registered_entity_id_is_kept`,
    `test_d48_lan_orders_name_the_first_box_0`, `test_d48_one_box_kobra_x_untagged_channel_marks_its_slot`;
    `test_d30_feeder_and_ace_devices` passes unchanged.
  - Nothing else changes: other printers' boxes, which all report ids 0 and 1 in list order today, map as before. The
    ledger keeps its format (COMPAT).
    **Already holds** — every existing test passes (640 before this beta, 659 with `tests/test_beta15.py`),
    unchanged but for the entity id strings of the three one-box Kobra X tests in `tests/test_beta3.py`, which
    follow the device's new name (B15-Q1); the ledger's format is untouched.
- **Tests:**
  - A Kobra X with the #64 box (one box, `id: -1`, model 40002, four PLA+ slots in status 5, `loaded_slot` 3):
    - `ace_spools` reads `active`, with four entries in `spool_info` and `box_info.box_id` `-1`;
    - `ace_loaded_slot` reads 4;
    - the four slot sensors show PLA+ with their colours, and their remaining grams come from the ledger;
    - while a job runs, the forecast exists for slot 4 and `job_filament_required` has a value;
    - when the job ends it is charged to slot 4 and its reel's signature, exactly as for a box with id 0;
    - the device is `<printer> Feeder`, model `Built-in feeder`.
  - The same box fed from the cloud record alone (no MQTT yet), and then a pushed `multiColorBox` report naming `id: -1`:
    the report updates that box and adds no second one.
  - Two boxes listed with ids `-1` and `0`: the first maps to the `ace_…` entities and the second to the `secondary_…`
    entities, and each report updates its own box.
  - Two boxes with ids `0` and `1` (Kobra S1, Kobra 3 with two ACE Pro units): every existing test passes unchanged.
  - A one-box Kobra X whose untagged `channel_no` 3 progress update still marks slot 3 (D4).
  - Drying, retract and auto-refill on the first box of the #64 printer send box 0.
  **Fixed in hass-anycubic-next@28f38ab** — every case is in `tests/test_beta15.py`:
  - the #64 box: `test_d48_the_64_box_is_the_first_ace` (`ace_spools` active, four `spool_info` entries,
    `box_info.box_id` −1, `ace_loaded_slot` 4, the four slots PLA+ in their colours and with their cloud colour
    groups, the drying and firmware entities), `test_d48_the_64_forecast_and_charge` (polls at 60 % and 66 %: the
    forecast is for slot 4 and `job_filament_required` has its value; at the end slot 4, store key `"3"`, is
    charged under its reel's signature and `ace_slot_4_filament_remaining` reads the ledger's figure),
    `test_d48_charged_exactly_as_a_box_with_id_0` (ids −1 and 0 charge the same), `test_d48_the_64_device_is_the_feeder`;
  - the record alone, then pushed reports naming `id: -1` (a partial report, a drying report, the full list, the next
    poll): `test_d48_a_report_naming_id_minus_1_updates_that_box`;
  - ids −1 and 0: `test_d48_two_boxes_minus_1_and_0_feed_their_entities` (the `ace_…` and `secondary_…` entities, each
    box's report and firmware entry), `test_d48_two_boxes_minus_1_and_0_map_by_place`,
    `test_d48_the_printer_list_row_matches_by_id_in_any_order`;
  - ids 0 and 1: every existing test, unchanged;
  - D4 on a one-box Kobra X: `test_d48_one_box_kobra_x_untagged_channel_marks_its_slot`;
  - orders: `test_d48_orders_name_the_first_box_0`, `test_d48_lan_orders_name_the_first_box_0`.
  Each fails on `main` at `04428ac` except `test_d48_charged_exactly_as_a_box_with_id_0[0]`, the control.
- The integration's version is raised to `3.0.0b15`. No frontend change is needed: the card reads the same entities.
  **Fixed in hass-anycubic-next@28f38ab** — manifest and `README.md` `3.0.0b15`; no dependency version changed; no frontend change.

### Beta 15 acceptance — 2026-12-22, `clean/beta15` @ `b692133` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b14), Home Assistant 2026.12.3, the real Kobra S1
in cloud mode (`--cloud-only`), idle, with `--actuate`. The unit tests on Python 3.13. Six mutations of the box lookup and
naming. The changed Python compared with 2.x; the secret scan; CI. No Kobra X is on the development machine: the #64 box is
covered by the implementation team's tests, built from the spec's values.

- **Upgrade.** The entry loads; data, options, devices and the filament ledger unchanged; no entity id changed or added;
  **131 compared entities match live** (the job preview's timestamp differs only by when each side fetched it); light
  off/on and part fan 20 % → 0 work over the cloud. The Kobra S1's boxes (ids 0 and 1) and device names are unchanged.
- **Mutations: 6 of 6 caught** — beta 14's id-based `ace_box` (14 tests fail), the feeder name only with two boxes, the
  naming rule ignoring a one-box Kobra X, a shared id taking the first box, the remembered feed kept by id, and an ACE
  feed's `unit_no` read one place off.
- **B15-Q1** answered: a new install's entity ids follow the device's name, as 2.x (`28f38ab`); the entity-id suggestion
  was removed and three `test_beta3.py` tests' ids changed to `…_feeder_…`. **B15-Q2, B15-Q3**: the interim choices stand.
- 659 tests (640 before), coverage 98 %; CI: all 7 checks pass.
- Similarity: the changed Python shares at most 7 lines with 2.x (Home Assistant imports already in `update.py`); the whole
  integration's longest run is unchanged (the error-code table). Secret scan: 0 hits in 7 files.

**Accepted.** Released as 3.0.0-beta.15.

## Beta 16 — the Kobra X camera light (D49)

### D49. A Kobra X's camera light is its own light entity
- **Source.** hass-anycubic #63 (Kobra X, 2.9.12): the printer light switches the head light, and the camera light, the LED
  an owner can see, cannot be switched. The #64 diagnostics (Kobra X, 3.0.0-beta.14) show the printer reporting two
  lights, type 1 and type 3, and the capability store holding `light_types: [1, 3]`. A Kobra X owner reports type 1 as the
  head light and type 3 as the camera light. A Photon P1 Max reports type 3 alone, and that is its printer light.
  2.9.14-beta.2 adds the entity in 2.x. 3.0 must match it, so an update from 2.x keeps it.
- **Expected:**
  - A new light `camera_light` on the printer device, named "Camera Light" (de `Kamerabeleuchtung`, es `Luz de la cámara`,
    fr `Éclairage de la caméra`, nl `Cameraverlichting`, zh-Hans `摄像头灯光`), icon `mdi:webcam`, on/off only like
    `printer_light`. Its unique id is built exactly as `printer_light`'s is, with the key `camera_light` (COMPAT §3: `<printer MAC>-camera_light`), so
    the entity 2.x created is the same entity.
    **Fixed in hass-anycubic-next@968f39e** — `light.py` `CAMERA_LIGHT` (key and translation key `camera_light`) and `CameraLight`, on the printer
    device, `ColorMode.ONOFF` only, built by `AnycubicEntity` as every entity is, so its unique id is `<MAC>-camera_light`.
    Names in `strings.json` and the six files in `translations/`, icon `mdi:webcam` in `icons.json`. Tests
    `test_d49_kobra_x_query` (unique id, translation key, device, name, colour modes, entity id),
    `test_d49_upgrade_from_2x_keeps_the_entity`.
  - It exists only on a printer whose known light types (reported now or remembered, BEHAVIOUR §3.13) include **3 and a lower type**.
    It is created when that first becomes true and is never created otherwise: not on a printer with one light (Kobra S1:
    type 2; Photon P1 Max: type 3 alone), and not on a printer that has reported no light.
    **Fixed in hass-anycubic-next@968f39e** — `Printer.has_camera_light` (`model.py`): 3 in `light_types` (live or remembered) and a type below 3.
    `CAMERA_LIGHT.ready_fn` keeps the entity pending until it holds, through the pending-entity rule every later entity
    uses (`entity.async_add_when_ready`, re-checked on every update of the printer, BEHAVIOUR §1.7); it is never
    dropped, so type 3 learned at runtime creates it then. Tests `test_d49_rule` (ten cases),
    `test_d49_a_2x_store_learns_type_3`, `test_d49_cloud_learns_and_switches_type_3`,
    `test_d49_kobra_s1_has_no_camera_light`, `test_d49_cloud_kobra_s1_has_no_camera_light`,
    `test_d49_type_3_alone_is_the_printer_light`, `test_d49_no_light_no_camera_light`. Availability: B16-Q1.
    The rule was amended at acceptance to types 1 and 3: see "D49 amended at acceptance" (hass-anycubic-next@9b2e2a1).
  - Its state is type 3's own report: on or off, or unknown while type 3 is remembered but not reported since the entry
    was set up (as `printer_light`, BEHAVIOUR §3.13). A light report naming type 3 changes only it; one naming another type does not
    change it.
    **Fixed in hass-anycubic-next@968f39e** — `Printer.light_on_of(type)`: the report of that type in the merged light list, else unknown;
    `camera_light` reads type 3, `printer_light` the lowest type, as before. Light reports are merged per type by
    `anycubic-lan`'s `PrinterState.apply` (a query replaces the list, a `control` report updates its own type), on both
    transports. Tests `test_d49_state_is_type_3s_own`, `test_d49_reports_change_their_own_light`,
    `test_d49_after_a_reload_with_a_fresh_printer`, `test_d49_cloud_learns_and_switches_type_3`.
  - Turning it on or off sends the light order with **type 3** (on: status 1, brightness 100; off: status 0, brightness
    0), over the cloud and LAN alike, exactly as `printer_light` sends its own type.
    **Fixed in hass-anycubic-next@968f39e** — `control.async_set_light` takes the light type, the lowest when none is given; `CameraLight` gives
    3. The cloud (order 1233, with the job's id when a job exists) and LAN transports already sent the type they were
    given. Tests `test_d49_lan_orders_name_their_own_type`, `test_d49_cloud_learns_and_switches_type_3`,
    `test_d49_after_a_reload_with_a_fresh_printer` (off from memory sends type 3).
  - `printer_light` is unchanged: still the lowest type, so on a Kobra X it stays the head light.
    **Already holds, kept by the fix** (hass-anycubic-next@968f39e) — `PrinterLight` is unchanged; `light_on` reads
    `light_on_of(light_type)`, the same lookup. Every existing light test passes unchanged; tests
    `test_d49_lan_orders_name_their_own_type` and `test_d49_cloud_learns_and_switches_type_3` (type 1 on a Kobra X),
    `test_d49_kobra_s1_has_no_camera_light` (type 2), `test_d49_type_3_alone_is_the_printer_light` (type 3).
- **Tests:**
  - A Kobra X light query with types 3 (off) and 1 (on): `printer_light` on, `camera_light` off.
  - A control report for type 3 on: `camera_light` on and `printer_light` unchanged; then type 1 off: the reverse.
  - Each entity's on and off sends its own type: 3 for `camera_light`, the lowest for `printer_light`.
  - A store holding `[1]` (a 2.x Kobra X install) learns 3 from a query naming both, and the entity is created.
  - After a reload with a fresh printer, `camera_light` exists and reads unknown.
  - A Kobra S1 (type 2) and a printer reporting type 3 alone get no `camera_light`, and the latter's `printer_light`
    switches type 3.
  - An upgrade from 2.9.14-beta.2 with the entity registered keeps its entity id and unique id.
  **Fixed in hass-anycubic-next@968f39e** — every case is in `tests/test_beta16.py`:
  - the query: `test_d49_kobra_x_query`;
  - control reports for types 3 and 1: `test_d49_reports_change_their_own_light`;
  - each entity's order: `test_d49_lan_orders_name_their_own_type`, `test_d49_cloud_learns_and_switches_type_3`;
  - a `[1]` store learning 3: `test_d49_a_2x_store_learns_type_3` (and over the cloud, from nothing:
    `test_d49_cloud_learns_and_switches_type_3`);
  - a reload with a fresh printer: `test_d49_after_a_reload_with_a_fresh_printer`;
  - one light: `test_d49_kobra_s1_has_no_camera_light`, `test_d49_cloud_kobra_s1_has_no_camera_light`,
    `test_d49_type_3_alone_is_the_printer_light`, `test_d49_no_light_no_camera_light`;
  - the upgrade: `test_d49_upgrade_from_2x_keeps_the_entity` (a registry entry `<MAC>-camera_light` with its own
    entity id, and a store `[1, 3]`);
  - the rule on the model: `test_d49_rule`, `test_d49_state_is_type_3s_own`;
  - an entity registered on a store without 3 (B16-Q2): `test_d49_a_registered_entity_waits_for_type_3`.
  Each fails on `main` at `b8ce851` except the four one-light and no-light tests, the controls.
- The capability store keeps every light type the printer has reported (still version 1; a store written by 2.x or an
  earlier beta with `[1]` reads as before and gains 3 when reported).
  **Already holds, kept by the fix** (hass-anycubic-next@968f39e) — `AnycubicRuntime.remember_light_types` is
  unchanged: new types are appended, the store stays version 1. Test `test_d49_a_2x_store_learns_type_3` (`[1]`
  becomes `[1, 3]`, version 1).
- The integration's version is raised to `3.0.0b16`. No frontend change is needed.
  **Fixed in hass-anycubic-next@968f39e** — manifest and `README.md` `3.0.0b16`; no dependency version changed; no frontend change.

### D49 amended at acceptance (specification team, 2026-12-23)
- **Source.** The acceptance run over the live install found the real **Kobra S1** remembering light types `[2, 3]`, and
  every snapshot of that install since 2.x (2026-09-28) holds the same: its light query names type 3 beside type 2. So
  D49's rule as written ("3 and a lower type") gave the Kobra S1 a `camera_light`. A probe on the real printer
  (cloud) then sent type 3 on and type 3 off: the printer answered neither (the entity stayed unknown 15 s after each),
  while a type 2 order is answered within seconds. Type 3 on a Kobra S1 is not a light an owner can switch.
- **Expected (replaces D49's creation rule):** `camera_light` exists only on a printer whose known light types (reported now
  or remembered) include **both 1 and 3**: the Kobra X. Not on a Kobra S1 (`[2, 3]`, `[2]`), not on a printer with type 3
  alone, not on one with no light. Everything else in D49 stands; `printer_light` is unchanged (on a Kobra S1 it still
  switches type 2).
- **B16-Q2** follows: a registered `camera_light` on a printer that does not meet the rule stays as Home Assistant leaves
  it, not provided by the integration. 2.9.14-beta.3 applies the same rule in 2.x.
- **Tests:** a Kobra S1 whose query names types 3 and 2, and one whose store holds `[2, 3]` (the live install), get no
  `camera_light`, and their `printer_light` switches type 2; a store `[1, 3]` and a query naming 1 and 3 still create it;
  `[1, 2, 3]`, if ever seen, creates it.
  **Fixed in hass-anycubic-next@9b2e2a1** — `Printer.has_camera_light` is true only when `light_types` (live or remembered)
  holds both 1 and 3 (`const.HEAD_LIGHT_TYPE`, `CAMERA_LIGHT_TYPE`); nothing else changed, so state, orders,
  `printer_light` and B16-Q2 stand as at 968f39e. Tests in `tests/test_beta16.py`:
  `test_d49_amended_kobra_s1_query_naming_3_and_2` (LAN: no `camera_light`, `printer_light` on and off send type 2, a
  type 3 report leaves it alone, the store becomes `[2, 3]`), `test_d49_amended_kobra_s1_store_2_3` (the live install's
  store: none at setup or after the query, `printer_light` sends type 2), `test_d49_cloud_kobra_s1_has_no_camera_light`
  (cloud: queries naming 2, then 3 and 2; `printer_light` sends type 2), `test_d49_amended_types_1_and_3_still_create_it`
  (store `[1, 3]`, a 1-and-3 query, store `[1, 2, 3]`, a 1-2-3 query: each creates it and its order sends 3, the
  printer light's 1), and `test_d49_rule`, whose case "2 and 3" now reads false, with cases added for `[2, 3]`
  remembered, 2 live with 3 remembered, 1-2-3 and 2 live with 1 and 3 remembered. The first three fail on 968f39e's rule
  (as do the rule's three new false cases); every other test passes unchanged.

### Beta 16 acceptance — 2026-12-23, `clean/beta16` @ `477b082` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b15), Home Assistant 2026.12.3, the real Kobra S1
in cloud mode (`--cloud-only`), idle, with `--actuate`, and a probe of the camera light on the real printer. The unit tests on
Python 3.13. Mutations of the rule, the state and the orders. The changed Python compared with 2.x; the secret scan; CI. No
Kobra X is on the development machine: its lights are covered by the implementation team's tests, built from the spec's values.

- **First run (`0d47e2c`), rejected.** The Kobra S1's store holds light types `[2, 3]` (since 2.x), so D49's first rule gave it
  a `camera_light`. A probe turned it on and off: the printer answered neither, while it answers a type 2 order within
  seconds. D49 was amended (`374a440`): types 1 and 3. Implemented at `9b2e2a1`.
- **Upgrade (`477b082`).** The entry loads; data, options, devices and the filament ledger unchanged; no entity id changed or
  added (no `camera_light` on the Kobra S1); **131 compared entities match live**; light off/on and part fan 20 % → 0 work
  over the cloud.
- **Mutations: 7 of 7 caught**: the first rule (a lower type), type 3 alone, type 1 alone, live types only (no memory), the
  camera light's state read from the lowest type, its order without type 3, and `async_set_light` ignoring the type given.
- **B16-Q1, B16-Q2** answered: the interim choices stand.
- 692 tests (659 before), coverage 98 %; CI: all 7 checks pass.
- Similarity: the changed Python shares at most 2 lines with 2.x; the whole integration's longest run is unchanged (the
  error-code table). Secret scan: 0 hits in 19 files.
- 2.x applies the same rule in 2.9.14-beta.3 (2.9.14-beta.2 had "a lower type").

**Accepted.** Released as 3.0.0-beta.16.

## Beta 17 — diagnostics keep only what debugs the account (D50)

### D50. The account block keeps an allow-list, not everything minus a deny-list
- **Source.** The #64 diagnostics (Kobra X, 3.0.0-beta.14) and the live install's (3.0.0-beta.16). D9 redacts credentials
  and identifiers, but `cloud.account` still carries about 50 fields of the Anycubic account record, most of them personal
  and none used to debug the integration: `sex`, `last_login_time`, `create_time`, `create_day_time`, `last_print_time`,
  `score`, `coin`, `balance`, `new_message`, `task_count`, `country_type`, `total` (posts, likes, favourites),
  `apply_designer_status`, `is_inner` and more. A field the cloud adds later appears too, unless D9 happens to match it.
- **Expected:**
  - `cloud.account` holds only these keys of the account record, when present, with their values as the cloud gives them
    (D9's rules still apply to them): `user_status`, `user_type`, `login_type`, `register_type`, `register_source`,
    `uploadsize_status`. Every other key is absent, not redacted: it does not appear in the download at all. A key the
    cloud adds later is absent too.
    **Fixed in hass-anycubic-next@9b0af06** — `diagnostics.ACCOUNT_KEYS` names the six keys; `_account_record` builds
    `cloud.account` from those the record has, in that order, with their values as given, and nothing else. The whole
    download still goes through `redact_data` afterwards, so D9's rules apply to the kept values. Tests
    `test_d50_the_allow_list`, `test_d50_a_live_shaped_record_keeps_six_keys`, `test_d50_an_unknown_key_is_absent`,
    `test_d50_keys_are_kept_in_the_allow_list_order`, `test_d50_kept_values_as_the_cloud_gives_them`,
    `test_d50_d9_still_applies_to_kept_values`. D50 supersedes D9's expectation for `cloud.account` only (B17-Q1):
    `test_beta3.py::test_d9_cloud_diagnostics_hide_tokens_and_personal_data` now asserts that `casdoor_user_token`,
    `tourist_device_id`, `nested` and `mobile` are absent from `cloud.account`, in place of the five lines that read
    them redacted; its other checks, including that no secret value appears anywhere in the download, are unchanged.
  - Without an account record (LAN-only, or before the first sign-in) `cloud.account` is as before (`null`).
    **Fixed in hass-anycubic-next@9b0af06** — no account record still gives `null`; LAN-only still has no `cloud` block at all
    (`null`), as before. Tests `test_d50_no_account_record_is_null`, `test_d50_lan_only_has_no_cloud_block`.
  - Nothing else in the download changes: `cloud.region`, `auth_mode`, `mqtt`, `last_poll_ok`, `cloud_files`, the
    printers, the ledger and the capabilities are as in 3.0.0-beta.16, and D9's redaction everywhere is unchanged.
    **Fixed in hass-anycubic-next@9b0af06** — only `_account`'s `account` entry changed. `tests/diagnostics_beta16.json` holds
    the downloads of two fixtures (a cloud account with LAN Mode, cloud files and a charged LAN print; a cloud account
    alone printing a cloud job, with cloud files), each without `cloud.account`, recorded from the integration at
    `3f4299a` (3.0.0-beta.16), identical on Python 3.13 and 3.14 and over repeated runs, holding only test-payload
    values. Tests `test_d50_the_rest_of_the_download_is_unchanged` (both fixtures),
    `test_d50_the_saved_downloads_fill_every_block`, `test_d50_the_saved_downloads_have_no_account_value`. Every other
    existing diagnostics test passes unchanged.
  - The account's user id still identifies nothing: it was already redacted, and now it is absent.
    **Fixed in hass-anycubic-next@9b0af06** — the record's `id`, shown before as a redacted `user_id`, is not kept. Tests
    `test_d50_the_user_id_is_absent`, `test_d50_a_live_shaped_record_keeps_six_keys` (a record with both `id` and
    `user_id`).
- **Tests:**
  - An account record shaped like the live one (every key listed above, plus `user_id`, `user_email`, `user_nickname`,
    `birthday`, `last_login_ip`, `casdoor_user_token`, `mobile`, `avatar`), with distinctive values: the download's
    `cloud.account` has exactly the six keys and their values; none of the other keys and none of their values appear
    anywhere in `json.dumps` of the download.
  - A record with an unknown key (`real_name`, a distinctive value): absent, key and value.
  - A record missing some of the six: those are absent, the rest kept; an empty record gives `{}`.
  - No account record: `null`.
  - The rest of the download is unchanged from 3.0.0-beta.16 for the same fixture (compare everything but `cloud.account`).
  **Fixed in hass-anycubic-next@9b0af06** — every case is in `tests/test_beta17.py`:
  - the live-shaped record: `test_d50_a_live_shaped_record_keeps_six_keys` (the six keys and values exactly; every
    other key absent from `cloud`, and from the whole download except `id`, `create_time` and `user_id`, which other
    records carry as in beta 16 (B17-Q2); none of their values anywhere in `json.dumps` of the download);
  - an unknown key: `test_d50_an_unknown_key_is_absent`;
  - some of the six missing, and an empty record: `test_d50_a_partial_record`, `test_d50_a_record_without_the_six`,
    `test_d50_an_empty_record`;
  - no account record: `test_d50_no_account_record_is_null`, `test_d50_lan_only_has_no_cloud_block`;
  - the rest of the download: `test_d50_the_rest_of_the_download_is_unchanged`, against `tests/diagnostics_beta16.json`.
  On `main` at `3f4299a` the module does not import (`ACCOUNT_KEYS` is new). With the beta-16 account block in its
  place, nine fail; the empty-record, no-record, LAN-only, D9-on-kept-values and saved-file tests, the controls, pass.
- The integration's version is raised to `3.0.0b17`. No frontend change is needed.
  **Fixed in hass-anycubic-next@9b0af06** — manifest and `README.md` `3.0.0b17`; no dependency version changed; no frontend change.

### Beta 17 acceptance — 2026-12-23, `clean/beta17` @ `57dedc7` with `anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.6

**Method.** The upgrade test over a fresh snapshot of the live install (3.0.0b16), Home Assistant 2026.12.3, the real Kobra S1
in cloud mode (`--cloud-only`), idle, with `--actuate`. The unit tests on Python 3.13. Mutations of the account trim. The
changed Python compared with 2.x; the secret scan over every changed file, the recorded beta-16 download included; CI. After
release, a diagnostics download from the live install.

- **Upgrade.** The entry loads; data, options, devices and the filament ledger unchanged; no entity id changed or added;
  **131 compared entities match live**; light off/on and part fan 20 % → 0 work over the cloud.
- **Mutations: 4 of 5 caught** — the whole record kept, one allow-listed key dropped, an extra key (`sex`) kept, an empty
  record read as none. The fifth (kept values not passed through `_plain`) is equivalent: the client's account record holds
  the plain JSON of the response, so nothing in it needs converting.
- **B17-Q1** answered: D50 supersedes D9's expectation for `cloud.account`; `test_d9_cloud_diagnostics_hide_tokens_and_personal_data`
  now asserts those keys are absent, and keeps every other check. **B17-Q2**: the interim choice stands.
- The recorded `tests/diagnostics_beta16.json` holds fixture values only: none of the live install's identifiers appear in it.
- 708 tests (692 before), coverage 97.6 %; CI: all 7 checks pass.
- Similarity: the longest run shared with 2.x is the six allow-listed key names, in the order D50 gives them (2.9.14-beta.4
  keeps the same six); the whole integration's longest run is unchanged (the error-code table). Secret scan: 0 hits in 9 files.

**Accepted.** Released as 3.0.0-beta.17.
