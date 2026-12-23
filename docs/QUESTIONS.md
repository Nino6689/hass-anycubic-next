# Questions from the implementation team

Ask here when a fact you need is missing from the specs. Do not look for the
answer elsewhere. The specification team answers below each question.

## Q1 — Field names inside LAN order payloads

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

anycubic-lan PROTOCOL §7.2 names the kind/action of the temperature, fan,
axis and ACE orders but says their `data` field names "should be confirmed
against a printer". BEHAVIOUR §5.3 says the payload is the cloud order's,
which the implementation team has no description of. **Interim choice**
(`lan.py`), modelled on the printer's own report shapes:

| Order | `data` sent |
|---|---|
| `tempature`/`set` | only the figure being changed: `{"target_nozzle_temp": n}` or `{"target_hotbed_temp": n}`. BEHAVIOUR §2.13 says the cloud sends the other figure as 0 with a heat type; without the heat-type field name, sending 0 might switch the other heater off, so it is left out. |
| `fan`/`setSpeed` | only the fan being changed: `{"fan_speed_pct": n}`, `{"aux_fan_speed_pct": n}` or `{"box_fan_level": n}` |
| `axis`/`move` | `{"axis": 1-4, "move_type": 0/1/2, "distance": mm}` |
| `axis`/`turnOff` | `{}` |
| `multiColorBox`/`setDry` | `{"multi_color_box": [{"id": box, "drying_status": {"status": 0/1, "target_temp": °C, "duration": min}}]}` |
| `multiColorBox`/`feedFilament` | `{"multi_color_box": [{"id": box, "feed_status": {"slot_index": i, "type": 1/2/3}}]}` |
| `multiColorBox`/`setInfo` | `{"multi_color_box": [{"id": box, "slots": [{"index": i, "type": material, "color": [r,g,b]}]}]}` |
| `multiColorBox`/`setAutoFeed` | `{"multi_color_box": [{"id": box, "auto_feed": 0/1}]}` |

What are the exact `data` objects the printer accepts for each?

**Applied in round 2.**

## Q2 — Public hooks missing from anycubic-lan 0.1.0

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

1. The axis binary sensors need the `axis`/`move` report's `state`
   (`doing`/`done`/`failed`, BEHAVIOUR §1.8), which `PrinterState` does not
   keep. **Interim choice**: `IntegrationLanClient` (in `lan.py`) overrides
   the client's private `_handle_message` and runs the public
   `parse_message` on each payload before anycubic-lan merges it. Could
   anycubic-lan offer a public raw-report listener (or keep the last axis
   move state), so the override can go?
2. `print_speed_pct` (BEHAVIOUR §2.2: "CMQTT/LAN print `updated`") is not
   parsed by anycubic-lan, so on LAN the sensor has no value (unavailable).
   Which field carries it in LAN reports, and can the library expose it?
3. anycubic-lan's `ACE_MODELS` still maps `40002` to "ACE Pro"; PROTOCOL
   §6.7 now says `40001`. The integration uses its own table (COMPAT §2).

**Applied in round 2.**

## Q3 — Shape of the `extfilbox` report

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

BEHAVIOUR §2.7 describes the external holder's material, colour and loaded
flag, but no LAN payload is documented (anycubic-lan keeps it as raw data).
**Interim choice** (`model.py`, `Printer.external_spool`): read the block
itself, or `data.external_shelves` when present; material from `type`, else
`material`; colour from `color` (`[r, g, b]`); loaded from `loaded`; the
holder is absent when `id`, material and `loaded` are all missing. What are
the real keys?

**Applied in round 2.**

## Q4 — Unique ids of a printer that reports no MAC

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

COMPAT §3 builds every unique id from the MAC. When the discovery document
has no `usn`, the entry's unique id is `lan-<host>` (COMPAT §1) but nothing
says what entity unique ids use. **Interim choice** (`coordinator.py`): the
broker's `deviceId`, upper-cased, in place of the MAC. Did 2.x do something
else here?

**Applied in round 2.**

## Q5 — Hybrid entry covering several printers

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

A cloud entry may list several `printer_ids`, but LAN Mode reaches one
printer (`options.lan_host`). Without the cloud there is no way to tell which
id it is. **Interim choice**: the first id in `printer_ids`, with a warning in
the log. Is there a better rule (in 2.x, the cloud matched it by model id)?

**Applied in round 2.**

## Q6 — How the frontend bundles reach the integration

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

FRONTEND §1.1 leaves the delivery open, and DECISIONS frontend 1 names the
PyPI package `anycubic-cloud-frontend` 1.0.0 without its interface (how the
integration asks for the directory, file names and component name).
**Interim choice** (`panel.py`): serve `custom_components/anycubic_cloud/www/`
when it contains `anycubic-card.js` and one `entrypoint*.js`; the panel's
component name is `anycubic-cloud-panel`. Nothing is registered when the
bundles are absent. Which interface should the integration use?

**Applied in round 2.**

## Q7 — 2.x cloud entries during the LAN-only beta

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

As instructed, a cloud entry without LAN Mode stays *not ready* (retried with
back-off) and gets a warning repair issue `cloud_not_supported_yet_<entry id>`
explaining that cloud support arrives in a later beta; its data and options
are never touched. Confirm this is the wanted user experience (the
alternative is a terminal setup error, which stops the retries).

**Applied in round 2.**

## Q8 — Cloud-only entities left in the registry of LAN entries

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

2.x created some cloud-sourced entities on LAN entries too (for example
`print_time_total_hrs`, the file lists, `mqtt_connection_active`,
`cloud_camera`). 3.0 does not create them on LAN entries, so Home Assistant
shows them as "no longer provided". **Interim choice**: leave them in the
registry (the user can delete them; nothing is removed automatically). Should
3.0 remove them, or keep providing them as always unavailable?

**Applied in round 2.**

## Q9 — Entity names and DHCP matchers

*Asked by the implementation team (Phase B, LAN), 2026-09-28.*

1. DECISIONS frontend 15 says to write all strings fresh, but COMPAT §3 says
   new installs keep 2.x entity ids only if the English entity names stay the
   same. **Interim choice**: entity names are taken from COMPAT's "Name (en)"
   column (a compatibility fact); every other string (flows, errors, issues,
   actions, states) is new text. The eight drying-preset buttons have no
   COMPAT name and got new ones ("Start drying preset N", "Secondary start
   drying preset N"). Please confirm.
2. COMPAT does not list the manifest's DHCP matchers. **Interim choice**:
   anycubic-lan PROTOCOL §8 — MAC prefix `A4E88D*`, hostnames `anycubic*`
   and `kobra*`.

**Applied in round 2.**

## Frontend — Phase C (implementation team, 2026-09-28)

**F1. How does the integration hand `card_config` to the panel?** FRONTEND.md
§1.2 says "passed as the panel's config". The frontend accepts both the object
itself as the panel config (ignoring Home Assistant's `_panel_custom` block)
and the object nested under a `card_config` key. Please confirm which the
integration will use.

**Applied in round 2.**

**F2. Python package interface.** The integration should call
`locate_dir()`, `entrypoint_js()`, `webcomponent_name()`, `card_js()` and
`card_hash()` (constants of the same values are exported as well). Is that
the interface the integration team expects, or should names change?

**Applied in round 2.**

**F3. Local/USB file refresh over LAN (DECISIONS frontend 12).** The frontend
cannot see whether a LAN link can deliver file lists. It currently offers the
refresh control when the `request_file_list_<source>` button exists and is not
unavailable, and (for local/USB) `mqtt_connection_active` does not report
`supports_mqtt_login: false`; otherwise it hides the control and shows the
notice. Is there, or should there be, a clearer signal (for example, the
request buttons going unavailable when the list cannot be fetched)?

**Applied in round 2.**

**F4. Translated state words (DECISIONS frontend 14).** The frontend
translates job and printer states with its own strings (`common.states.*`) and
title-cases words it does not know. Will the integration ship entity state
translations for `job_state` and `current_status`? If so, the frontend could
use Home Assistant's own state formatting instead.

**Applied in round 2.**

**F5. Disabled entities (FRONTEND.md §3.2).** The frontend treats an entity as
absent unless it is in `hass.entities` **and** has a state object, so a
disabled entity is missing either way. No answer needed unless that is wrong.

**Applied in round 2.**

**F6. ETA more than a day away.** The `ETA` stat shows a clock time only, as
specified; a job ending tomorrow shows just the time. Should it add the day?

**Applied in round 2.**

## Phase E2 — the cloud half (implementation team, 2026-09-28)

Asked while building the cloud half on `anycubic-cloud-client` 0.1.0. Each
interim choice is marked in the code with its number (`E2-Qn in
docs/QUESTIONS.md`).

**E2-Q1. The Agora SDK key for encrypted camera channels.** The library's
Agora client needs the RSA public key embedded in `agora-rtc-sdk-ng` 4.24.0
to join an encrypted channel (its QUESTIONS Q6); the Kobra S1's camera
answers with `AES_256_GCM2`. The integration has no source for that key.
**Interim choice** (`camera.py`): the session is built without it, so an
unencrypted channel streams and an encrypted one fails with a clear
"Could not open the Anycubic cloud camera" error. Where should the key come
from - loaded by name like the app credentials (CLOUD.md §1), or shipped in
the library?

**E2-Q2. Setup after repeated transient answers.** BEHAVIOUR §5.7 and
PROTOCOL A §3.7 say setup retries a "request error" answer 3 times, 10 s
apart, then fails with a *terminal* error. A terminal error leaves the entry
failed until the user reloads it, which a cloud outage or a rate limit at
Home Assistant start-up would cause. **Interim choice** (`cloud.py`,
`CloudAccount._async_setup_retry`): the 3 retries 10 s apart are kept, then
the entry is *not ready* and Home Assistant keeps retrying with back-off.
Confirm, or should it be terminal after all?

**E2-Q3. The expiry repair's links.** BEHAVIOUR §5.6 names placeholders
`tool_macos`, `tool_windows`, `tool_browser` ("the three helper links") and a
learn-more link "to the token tools", but not their addresses. **Interim
choice** (`cloud.py`, `HELP_URL`): all four point to the token section of
the 2.x README, `https://github.com/Nino6689/hass-anycubic#getting-a-token`.
Which addresses should they be?

**E2-Q4. The legacy `auth_mode_*` steps.** DECISIONS V9 says to drop them;
this phase's task asks for COMPAT §1's step ids including the auth-mode pick.
**Interim choice** (`config_flow.py`): `auth_mode_pick`, `auth_mode_web`,
`auth_mode_slicer` and `auth_mode_android` exist as BEHAVIOUR §5.8 describes
(fixed mode, quotes stripped, no other checks; a re-authentication through
them neither clears the store nor reloads), and no menu leads to them, as in
2.x. Should they be removed instead?

**E2-Q5. Printers not loaded at setup.** BEHAVIOUR §1.7 says a selected
printer not loaded at setup is picked up by a later refresh; G23 says a
printer the cloud cannot supply at setup makes the entry *not ready*.
**Interim choice** (`__init__.py`): not ready (the retried setup then picks
the printer up), since an offline printer still has a cloud record. The one
exception: a hybrid entry whose cloud is unavailable at setup runs its LAN
printer and leaves the others to the next setup. Is a runtime pickup still
wanted on top?

**E2-Q6. Re-authentication with another account's token.** Nothing says what
happens when the new token belongs to a different Anycubic account than the
entry (its unique id). **Interim choice** (`config_flow.py`): abort
`wrong_account` and change nothing, as Home Assistant integrations usually
do. Confirm.

**E2-Q7. The outage log.** BEHAVIOUR §5.5 wants a cloud outage logged once
(warning) and its recovery once (info). The integration does so; Home
Assistant's coordinator also logs its own standard line once per printer at
the start of the outage (error) and at recovery (info). **Interim choice**:
both are kept. Should the coordinator's line be suppressed?

**E2-Q8. The token store's app keys.** The 2.x store also holds
`app_id`, `app_secret`, `app_version` and `app_client_id`. The library never
exports Anycubic's credentials, so 3.0 saves only `auth_token`,
`auth_access_token`, `device_id` and `auth_mode`; 2.x reads back only the
first three, so a downgrade keeps working. Confirm that dropping the four app
keys from the store on the first save is acceptable.

**E2-Q9. The cloud file list on a printer in LAN Mode.** The cloud list is
the account's, over HTTP, so `request_file_list_cloud` stays available on a
hybrid entry whose printer is on LAN (answer F3: available whenever the list
can be fetched), while the local and USB buttons are unavailable there.
Confirm.

**E2-Q10. A multi-colour job that uses the second ACE.** BEHAVIOUR §3
tracks only the first ACE's slots, so §3.5's split drops colours with a
`paint_index` of 4 or more: their grams reach no slot, and no totals, cost or
nozzle wear. Should those grams still be booked in the totals, cost (unpriced)
and nozzle wear, without a slot? Until answered they are dropped, as in 2.x.

## Beta 6 — D26–D32 (implementation team, 2026-11-23)

Interim choices are in place; each can change without touching stored data.

**B6-Q1. D26: a `getSliceParam` reply for another task.** The reply names
its task (`taskid`). **Interim choice** (`model.Printer.job_paints`): its
breakdown is used only while the running job has that number; a reply that
names no task is bound to the job running when it arrives (never a later
one). The job record's own `paint_infos` win whenever they are present.
Confirm.

**B6-Q2. D27: timings.** "Up to a few seconds" and "a small number of
times" are not given as numbers. **Interim choice**
(`anycubic_cloud_client.kinesis`): the offer waits up to 5 s for
`pushStarted`, each offer waits 5 s for an answer, and the offer goes out
3 times in all before the stream fails. Confirm or give the numbers.

**B6-Q3. D27: re-login on an incomplete `token` block, and the wording.**
An incomplete block "counts as no credentials", so with a slicer access
token the client forces a fresh login and sends the order once more, as it
does with no block at all. When a block came back incomplete the error says
so ("incomplete credentials"); only when neither block came back does it
still mention another Anycubic session. Confirm.

**B6-Q4. D27: TURN servers.** The KVS signalling also offers TURN servers
(`GetIceServerConfig` on the HTTPS endpoint); D27 does not mention them and
they are not fetched. The browser uses Home Assistant's own ICE servers
(STUN), so a viewer and printer both behind strict NATs may not connect.
Should the integration fetch the channel's TURN servers and hand them to the
browser (`async_get_webrtc_client_configuration`)?

**B6-Q5. D29: which slots, and when.** **Interim choice** (`ledger.py`,
`model.paint_slot_map`): first ACE only (BEHAVIOUR §3.1); the match is made
while the job runs, against the slots as reported then, and the last match
seen is used at the end (a reel swapped after the print ends does not move
the charge). A colour of a paint with no `paint_color` means no match.
Confirm.

**B6-Q6. D30: `current_filament` on a Kobra X with an ACE.** D30 names the
two feeding steps only. `extfilbox`/`auto` `current_filament` `"<box>-<slot>"`
still changes nothing on a multi-box Kobra X (as before Beta 6), although
counting box 0 as the feeder would agree with D30. Should it select box
`<box>`? Also: an existing install's ACE device is renamed to
`<printer> Feeder` / `<printer> ACE 2 Pro` on the next start (entity ids and
identifiers do not change; a name the user set is kept). Confirm that the
rename is wanted for existing installs.

**B6-Q7. D31: open details.** **Interim choices** (`energy.py`, `sensor.py`):
- The job's electricity cost is known only if a price was in force at the
  job's start and at every booked reading; otherwise it is unknown for the
  whole job, never a partial sum.
- A drop or a jump over 5 kWh is not booked, and the new reading becomes the
  base for the next rise (a meter reset then counts from its new value). A
  meter unit other than Wh/kWh/MWh is treated as a non-number.
- `job_energy` and `job_electricity_cost` read unavailable while no job is
  in progress (the "so far" figure has no job). The energy sensors have no
  state class either.
- "Exactly one printer printing" counts only printers whose state has been
  read since setup.
- A negative number from the price entity is used as is (a credit), since
  the entity wins "whenever it reads a number"; the fixed price is 0 or more.
- Changing the energy sensor starts from the new meter's own reading.
- `last_job_total_cost` exists only with a meter configured; it adds the
  ledger's last filament cost and the meter's last electricity cost, which
  are the same job except right after upgrading.
- Stored in a new store of its own, `anycubic_cloud.energy.<entry id>`,
  so the ledger's 2.x shape (COMPAT §6) is untouched. It is not removed with
  the entry, like the ledger.
- Translations: the integration ships English only, so only `en.json`.
  (Since Beta 12, D45: also `de`, `es`, `fr`, `nl` and `zh-Hans`.)

**B6-Q8. D32 and the panel's drying figure.** D32 says the card's bar should
fill "like the print bar and the panel". FRONTEND.md (panel ACE group) says
the panel's drying progress is the elapsed share, but the panel code shows
the remaining share (DECISIONS frontend 9 "time remaining on both").
**Interim choice**: only the card changed (`dryingElapsedPercent`); the panel
is untouched. Should the panel's figure become the elapsed share too?

## Beta 9 — D41–D42 (implementation team, 2026-12-17)

Interim choices are in place; each can change without touching stored data.

**B9-Q1. D42: "reads unknown".** D42 says `job_time_elapsed` reads unknown,
and its tests ask for the sensor "reading unknown, not 0" through Home
Assistant. BEHAVIOUR §0.3 says a sensor with no value is **unavailable,
never unknown** (2.x's convention, which automations rely on), and D33's
"unknown (not 0)" was accepted as unavailable. **Interim choice**
(`sensor.AnycubicSensor.available`, unchanged): the figure has no value, so
the sensor shows `unavailable`, never `0`, while the job's other sensors
(e.g. `job_time_remaining`) stay available. Should `job_time_elapsed` alone
read Home Assistant's `unknown` instead, as an exception to §0.3?

**Answered (PR #18): keep `unavailable`.** BEHAVIOUR §0.3 stands with no
exception; 2.x shows this sensor as unavailable when it has no value. D42's
"unknown" meant "no value, never 0". Closed; nothing changed.

**B9-Q2. D41: the slot sensor's attributes.** COMPAT §3.1 names `slot`,
`sku`, `color_hex`, `colors_hex` and `spool_loaded` but gives no types or
meanings, and D41 says "as 2.x gives them", which the implementation team
cannot read. The types and meanings 3.0 gives are now written in COMPAT
§3.4 (from BEHAVIOUR §2.8 and the code). Two of them need confirming
against 2.x:
- `slot` on the second ACE is the slot's number **within its unit** (1–4),
  not 5–8 like the entity key. Which does 2.x give?
- `spool_loaded` is true when the slot's `status` is 5 (the printer reports
  the reel loaded), not whenever the slot holds a reel (`edit_status`).
  Is that 2.x's meaning?

**Answered (PR #18).** `spool_loaded`: confirmed — true when `status` is 5,
false otherwise, whatever `edit_status` says. `slot`: 2.x numbers it across
both units, the same N as the key; see B9-A1. Closed.

**B9-Q3. D42: a top-level figure over the limit mid-job.** For a job whose
elapsed time is still the record's top-level figure (never seen over MQTT,
no `settings.print_time`), a later record over the limit makes it unknown,
rather than keeping the last figure within the limit; the next figure is
then taken whatever it is ("unknown counts as no figure held"). Once the
printer has given the time (a push or `settings`), the top-level figure is
ignored as in D39, over the limit or not. Confirm.

**Answered (PR #18): confirmed** as written. Closed.

**B9-A1. D41: the `slot` attribute on the second ACE (acceptance request,
PR #18).** `…_ace_slot_N` reads `slot` = N for every N in 1–8
(`ace_slot_6` reads 6, not 2). **Done** in hass-anycubic-next@0f830b3
(`sensor._slot_attrs`); keys, unique ids, devices and stored data are
unchanged. The card (`frontend/src/lib/ace.ts`) reads `slot` from the
units' `spool_info`, not from the slot sensors; `spool_info` still counts
1–4 per unit, so the card's behaviour is unchanged and `frontend/` is
untouched. Tests `test_d41_b9_a1_slot_is_the_keys_number`,
`test_d41_slot_sensor_attributes[6-1]` (both fail without the change).
Closed.

## Beta 10 — D43 (implementation team, 2026-12-21)

**B10-Q1. D43: the libraries' own `AceBox.loaded_slot`.** Both
`anycubic-lan` (`AceBox.loaded_slot`) and `anycubic-cloud-client`
(`AceBox.loaded_slot`) still fall back to the *first* slot in status 5. The
integration no longer reads either property: the box's own field
(`loaded_slot_raw`) is read, and the fallback with D43's two limits is the
integration's (`Printer._status_loaded_slot`), because the second limit
(another unit reporting its own slot) needs every unit of the printer, which
a single box cannot see. **Interim choice:** the libraries are left
unchanged, so Beta 10 needs no library release and the pins stay at
`anycubic-lan` 0.1.3 and `anycubic-cloud-client` 0.1.5. Should the
libraries' property also give a slot only when exactly one slot is in
status 5 (D43's first point), for other users of the libraries?

**Answered (PR #20): leave the libraries as they are for Beta 10.** D43's
second limit needs every unit, so the integration is its place. Whether
`AceBox.loaded_slot` should also apply D43's first limit goes to each
library's own list for its next release. Closed for 3.0.

**B10-Q2. D43: "reports its own `loaded_slot`".** The second limit is read
from each other unit's reported `loaded_slot` field as it stands in the
printer's state (after D12's merge of the printer's own reports over a
polled record), 0 or more. A slot named only by a feed report (D10, D13) is
not "its own": while such a slot stands it already wins on its own unit and
clears the others (`fed_slots`), so it never meets the fallback. The
fallback stays on the first unit only, as before. Confirm.

**Answered (PR #20): confirmed** as written. Closed.

**B10-Q3. D43: a rise while neither unit feeds, mid-job.** D43's test "both
−1 feeds no slot, and a job that rises meanwhile is charged to no reel" holds
for a job that has not yet been seen feeding from any slot. Once a slot has
fed during the run, a rise reported while neither unit names a slot is
booked to the last slot seen, as D24 says ("without a slot now, the last one
seen is kept"); it is never booked to the first unit's slot 1 by the
fallback any more. **Interim choice:** D24 unchanged
(`test_d43_the_51_print_through_the_ledger` books those rises to the slot
that fed last). Should such rises go to no slot instead?

**Answered (PR #20): keep D24.** On a two-unit printer that gap is the
filament change, and its purge comes from the reel that last fed or the one
loading; the slicer's totals include the purge. A run not yet seen feeding
still books nothing. Closed.

**B10-A1. D43: the other unit on its first slot (acceptance request, open).**
Mutation testing of `Printer._status_loaded_slot` caught 7 of 8 mutants. The
survivor reads the second limit as "another unit's own `loaded_slot` above
0" instead of "0 or more": no test has the other unit on its first slot.
Add one case: first unit `[4, 5, 4, 4]` at −1, second unit's own
`loaded_slot` 0 → loaded slot 5. It must fail with `> 0`. The code is right
today (read, and the live printer behaves as D43 says), so Beta 10 ships
without it; the test goes in with the next beta.

**Done** in hass-anycubic-next@6ee2f02: `test_b10_a1_the_second_unit_on_its_first_slot`
(`tests/test_beta10.py`). First unit `[4, 5, 4, 4]` at −1, the second unit's
own `loaded_slot` 0 → slot 5, and the first unit has no loaded slot. It fails
with `> 0` in `Printer._status_loaded_slot` and passes with `>= 0`. No code
changed.

## Beta 11 — D44 (implementation team, 2026-12-21)

Interim choices are in place in `anycubic-cloud-client` 0.1.6
(`broker_tls.py`); each can change without touching stored data.

**B11-Q1. D44: subjectAltName with IP entries and no DNS name.** D44 reads
the broker's certificate "by the DNS names in subjectAltName when there are
any, else by the subject common name". A certificate whose subjectAltName
holds only IP entries has no DNS names, so for a host name the common name is
read. (RFC 6125 would read no common name once any subjectAltName is present.)
**Interim choice:** D44 as written: no DNS entries means the common name
(`test_d44_rule_alt_names_without_dns_entries_fall_back_to_the_common_name`).
An IP host is still matched only against IP entries. Should any
subjectAltName at all switch the common name off?

**Answered (PR #22): confirmed, D44 as written.** The chain is pinned to
Anycubic's own root and the real broker has no subjectAltName at all.
Closed.

**B11-Q2. D44: the CI Python on OpenSSL 4.** The brief (issue #21) says uv's
CPython 3.14.11 bundles OpenSSL 4.1.1. Installed by uv 0.13.17 here,
`cpython-3.14.11-macos-aarch64-none` reports OpenSSL 3.5.10, and the Ubuntu
`setup-python` 3.13 and 3.14 report 3.5.5. Homebrew's `python@3.14` (3.14.11)
links `openssl@4`. **Interim choice:** the library's OpenSSL 4 job runs on
`macos-latest` with Homebrew `python@3.14`. It prints `ssl.OPENSSL_VERSION`
and fails unless that is 4.x (it reported 4.1.1 on PR #8). This integration
gets no OpenSSL 4 job: its cloud MQTT TLS is entirely the library's, and its
tests replace the MQTT link. Is a macOS runner acceptable, and does the
integration need its own OpenSSL 4 job?

**Answered (PR #22): confirmed on both.** The macOS job is acceptable, and
the integration needs no OpenSSL 4 job (its MQTT TLS is the library's). The
brief was wrong about uv's 3.14.11. Closed.

**B11-Q3. D44: "never `*.com`".** Without a public-suffix list, a wildcard is
taken only when at least two labels follow it: `*.com` and a lone `*` name
nothing, while `*.anycubic.com` does. `*.co.uk` (a two-label public suffix)
would still match `x.co.uk`. **Interim choice:** the two-label rule only, no
public-suffix list, since the pin is Anycubic's private root. Is that enough?

**Answered (PR #22): yes.** Closed.

## Beta 12 — D45 (implementation team, 2026-12-22)

Interim choices are in place in `translations/` (hass-anycubic-next@2daccbe)
and `.github/workflows/validate.yaml` (@29d1e91); each can change without
touching stored data, though a changed entity name also changes the id of
entities created after it in `de`, `es`, `fr` and `nl`.

**B12-Q1. D45: the card has no strings in the five languages.** D45 says
the card speaks `de`, `es`, `fr`, `nl` and `zh-Hans` and that its strings may
be read so the card and the integration call the same thing the same. At
`b28b8d7` those five files in `frontend/src/localize/languages/` are `{}`:
the card shows English in every language (FRONTEND §5.1 still lists six
complete languages). **Interim choice:** the integration's words follow Home
Assistant's own terms alone; the card is not translated in this beta, which
D45 does not ask for. Should the card get the same five languages in a later
beta, from the same words?

**Answered (PR #24): yes, in the next beta (D46),** from the integration's words in this beta, before 3.0.0 stable. FRONTEND §5.1 overstated what was there; this beta did not need it. Open as D46.

**B12-Q2. D45: the printer's menu path.** Three strings tell the user where
LAN Mode is on the printer: "Settings → Network → LAN Mode" (and "Settings →
Network"). D45 keeps "LAN Mode" as the printer's screen shows it, and the
spec does not say how the screen words "Settings" and "Network" in other
languages. **Interim choice:** the whole path is kept in English in every
language, like the setting's name. Does the printer show these menus
translated, and if so, in which words?

**Answered (PR #24): keep the path in English.** The printer's screen language is the user's choice and its words in other languages are not known to us, so the English path is the safe reference. Closed.

**B12-Q3. D45: HACS and the repository's topics.** HACS validation
(`hacs/action`) passes nine of its ten checks; the tenth fails with "The
repository has no valid topics", a GitHub repository setting rather than a
file. **Interim choice:** the `HACS` job ignores `topics`, so it guards the
files. Could the repository get topics (for example `home-assistant`,
`hacs`, `integration`, `anycubic`, `3d-printing`), after which the ignore
goes?

**Answered (PR #24): done.** The repository has the topics `home-assistant`, `hacs`, `integration`, `anycubic` and `3d-printing`, and the `ignore: topics` line is gone (hass-anycubic-next@c6ee12b); all ten HACS checks pass. Closed.

**B12-Q4. D45: "Secondary ACE".** The second ACE's entities are named
"Secondary ACE …" in English. **Interim choice:** each language says "second
ACE" (`zweite ACE`, `segundo ACE`, `deuxième ACE`, `tweede ACE`,
`第二台 ACE`), never "ACE 2", which reads as the product ACE 2 Pro. Is that
right?

**Answered (PR #24): yes, "second ACE", never "ACE 2".** Closed.

## Beta 13 — D46 (implementation team, 2026-12-22)

Interim choices are in place in `frontend/src/localize/` (hass-anycubic-next@fec0bfd);
each is a string or a few lines of the card and changes no stored data.

**B13-Q1. D46: the word filled into the confirmation.** D46 calls
`common.actions.pause`, `resume` and `cancel` button labels and asks for new
keys where a language needs another form of the word. In 3.0 they are not
labels: the card's buttons use `card.controls.*` and
`card.print_settings.print_*`, and these three fill only
`card.print_settings.confirm_message` (lowercase in English, "pause",
"resume", "cancel"). **Interim choice:** no new key; each language's three
hold the form its sentence takes there (`pausieren`, `pausar`,
`mettre en pause`, `pauzeren`, `暂停`, and likewise for the other two), and
`confirmMessage()` in `localize` builds the sentence, which the tests pin word
for word in all six languages. The Dutch sentence says "printtaak", the
integration's word for the job, so it reads "Wil je de printtaak pauzeren?".
Should these three move to keys of their own (for example
`card.print_settings.confirm_verbs.*`, or a whole sentence per verb) so that
a later button can never pick up the sentence form?

**Answered (PR #26): keep the interim choice.** No new keys: the three are used only in the confirmation sentence, and the tests pin it word for word. Closed.

**B13-Q2. D46: "Colour box" or "ACE".** The card's English says "Colour box"
(`panels.main.groups.ace`, the panel's `ace_fw_version` and
`ace_fw_update_available` fields, `panels.print.slots`,
`printer_art.kobra_s1_combo`), where the integration names the same unit
"ACE" in every language ("ACE Firmware", "ACE-Firmware", …). D46 asks that
the same thing be called the same in the card and the integration.
**Interim choice:** the five languages say "ACE", as a name (`ACE-Firmware`,
`Firmware del ACE`, `Micrologiciel de l'ACE`, `ACE-firmware`, `ACE 固件`;
"Geschlossen mit ACE" for the drawing); English is unchanged, as D46 asks.
Should the English card say "ACE" too, or should the translations say
"colour box" in each language?

**Answered (PR #26): the English card says "ACE" too** (request B13-A1). Done in hass-anycubic-next@0f97e4b: "ACE", "ACE firmware", "ACE update", "ACE slots, one per colour in the file (for example 1, 2)", "Enclosed with ACE"; a test keeps "colour box" out of the English strings. Closed.

**B13-Q3. D46: slot numbers typed on a Chinese keyboard.** The print page
splits slot numbers on spaces, ASCII commas and semicolons (`parseSlots`). A
Chinese input method usually types the full-width comma "，", which the
parser refuses ("Slots must be whole numbers…"). **Interim choice:** the
Chinese help text asks for ASCII commas ("以英文逗号分隔"); the parser is
unchanged, since D46 changes no behaviour. Should `parseSlots` also accept
"，" and "；"?

**Answered (PR #26): yes, `parseSlots` accepts full-width separators** (request B13-A2). Done in hass-anycubic-next@0f97e4b: it also splits on "，", "；" and "、", and the Chinese error text no longer asks for English commas. Closed.

**B13-Q4. D46: the minutes word in Chinese.** "Units stay as they are." The
card writes `common.values.minutes` and `card.drying_settings.button_minutes`
("min") after a number. **Interim choice:** "min" in `de`, `es`, `fr` and
`nl`, which write it so; "分钟" in `zh-Hans`, as the integration's Chinese does
in its option labels ("预设 1 时长（分钟）"). °C and % stay everywhere. Is
"分钟" right, or should Chinese keep "min" too?

**Answered (PR #26): "分钟" in zh-Hans is right.** Closed.

## Maintenance M1 (implementation team, 2026-12-22)

Interim choices are in place in `frontend/package.json` and `package-lock.json`
(hass-anycubic-next@8ec21b4); none changes the bundles, which build byte for
byte as before.

**M1-Q1. M1: the Node version the frontend's tools need.** vitest 5 needs
Node 22.12 or later (`^22.12.0 || ^24.0.0 || >=26.0.0`), and
@rollup/plugin-terser 1.x Node 20. `frontend/package.json` still says
`"engines": { "node": ">=20" }`; CI's `frontend.yaml` uses Node 22 (today's
22.x, so it is met), and only the tests need 22.12: the lint, type-check and
build tools ask for no more than Node 20 (not tried on 20 here). **Interim choice:** `engines` unchanged, since M1 changes
only the two ranges and the lockfile, and `engines` doesn't reach the shipped
bundles or the Python package. Should `engines` say `>=22.12` so that a
contributor on Node 20 is warned before `npm test` fails? The lockfile's
narrowest ranges: vitest 5.1.2 `^22.12.0 || ^24.0.0 || >=26.0.0` (no 23 or
25), and `eslint-visitor-keys` 5.0.1 under `@typescript-eslint/visitor-keys`
`^20.19.0 || ^22.13.0 || >=24` (already so before M1), so together
`^22.13.0 || ^24.0.0 || >=26.0.0`, as the automated review on PR #29
suggests.

**Answered (PR #29): set `engines.node` to the true range, `^22.13.0 || ^24.0.0 || >=26.0.0`, and the lockfile's root `engines` to match.** Done in hass-anycubic-next@2c7a629. Closed.

**M1-Q2. M1: vite is not listed.** vitest 5 no longer depends on vite; vite
is its required peer, and npm installs it (8.4.4, in the lockfile) without
an entry in `devDependencies`. Nothing in this repository imports vite
itself (`vitest.config.ts` imports `vitest/config`). **Interim choice:** not
listed, so `vitest` alone decides the vite range. Should `devDependencies`
name `vite` (for example `^8.4.4`), so that the version is chosen here
rather than by npm's peer resolution (Yarn and pnpm without auto-installed
peers would otherwise not install it)?

**Answered (PR #29): list `vite` in `devDependencies` at the version now installed, with a caret range.** Done in hass-anycubic-next@2c7a629: `"vite": "^8.4.4"`; the lockfile keeps 8.4.4 and drops the `peer` flag from vite and its dependencies. Closed.

**M1-Q3. M1: ranges whose floor is still a vulnerable version.**
`npm audit fix` moved `typescript-eslint` in the lockfile from 8.70.1 to
8.76.0 but left `package.json`'s `^8.70.1`; the lockfile is what `npm ci`
and Dependabot read, so the audit is clean. **Interim choice:** the range is
unchanged, as `npm audit fix` leaves it. Should the ranges' floors be raised
to the fixed versions (`typescript-eslint` `^8.76.0`), so that an install
without the lockfile can't pick a vulnerable one?

**Answered (PR #29): raise `typescript-eslint`'s range to `^8.76.0`.** Done in hass-anycubic-next@2c7a629; the lockfile already had 8.76.0. Closed.

## Beta 14 — D47 (implementation team, 2026-12-22)

Interim choices are in place in `frontend/src/lib/number.ts` and its callers
(hass-anycubic-next@93b8889); each changes only how a number is written and no
stored data.

**B14-Q1. D47: the "quote_decimal" number format.** D47 lists six values of
`hass.locale.number_format`; Home Assistant's profile offers a seventh,
"quote_decimal" (`1'234.5`, as in Switzerland). **Interim choice:** it is
taken and written as Swiss German (Intl locale `de-CH`: an apostrophe between
thousands and a decimal point), as Home Assistant's own cards write it. Any
other value the card does not know follows the display language. Is that
right, or should "quote_decimal" follow the language like an unknown value?

**Answered (PR #30): yes, `quote_decimal` follows Home Assistant (Swiss German).** Closed.

**B14-Q2. D47: where the currency symbol goes when the setting is not
"language".** "Cost with a currency … keeps doing so, now with the same
separator choice." Intl's currency format places the symbol by locale, so the
locale the setting picks decides the symbol's place too: German with
"comma_decimal" writes `€1,234.50`, English with "decimal_comma" `1.234,50 €`,
and "none" `€1234.50`. **Interim choice:** the whole currency format follows
the setting's locale, as Home Assistant's own frontend does. Should the
symbol instead stay where the display language puts it, with only the
separators changed (`1,234.50 €` for German with "comma_decimal")?

**Answered (PR #30): yes, match Home Assistant; the setting's locale places the symbol too.** Closed.

**B14-Q3. D47: the move pad's step chips.** The move pad shows the
`axis_step` select's options as chips (for example `0.1`, `1`, `10`), and a
tap sends that option back to Home Assistant unchanged. **Interim choice:**
the chips show the option text as it is (`0.1` in German too), as Home
Assistant's own select shows a select's options; slot numbers and drying
preset numbers, which are names (`1`–`4`), are also left as they are. Should
the chips be written in the user's number format (`0,1`), still sending the
option unchanged?

**Answered (PR #30): the step chips are shown numbers, so format them** (request B14-A1). Done in hass-anycubic-next@5995e38: the chips read `0,1 mm` in German and `0.1 mm` in English, and the option sent to Home Assistant is unchanged, both tested. Slot and preset numbers are whole numbers and stay as they are. Closed.

**B14-Q4. D47: clock times and FRONTEND §4.1.** The ETA's clock time
(`14:05`, `2:05 pm`) and its weekday are times, which Home Assistant sets
with a separate "time format" setting, and the card already follows
`use_24hr` for them. **Interim choice:** clock times are unchanged; durations
(`5h 3m`) pass their numbers through the formatter, which only shows for 1000
days or more. FRONTEND §4.1's "Value formatting" does not yet say that numbers
follow the user's number format; the implementation team left the
specification text as it is. Should FRONTEND §4.1 say so, and should the ETA
follow `hass.locale.time_format` later?

**Answered (PR #30): fine.** The specification team updates FRONTEND §4.1 itself; the implementation team does not edit it. Closed.

## Beta 15 — D48 (implementation team, 2026-12-22)

Interim choices were put in place in hass-anycubic-next@bcc9480; the answer to B15-Q1 is in hass-anycubic-next@28f38ab (`model.py`, `cloud_state.py`, `entity.py`,
`update.py`); none changes a unique id, a device identifier or stored data.

**B15-Q1. D48: the entity ids of a new install of a one-box Kobra X.** Home Assistant builds a new entity's id from
its device's name. Named `<printer> Feeder` from the first refresh, a new one-box Kobra X would get
`sensor.<printer>_feeder_ace_spools` (as 2.x and D30's two-box Kobra X give), where betas 1–14 gave
`sensor.<printer>_<model>_ace_spools`. Three existing tests set up a one-box Kobra X and read its box's entities by the
old ids (`test_beta3.py::test_d10_kobra_x_without_ace_follows_its_own_feeder`,
`test_d10_kobra_x_with_an_ace_leaves_the_loaded_slot`, `test_d12_cloud_refresh_keeps_the_reported_slot`), and D48 says
the entity ids do not change. **Interim choice:** only the device's name and model change; a *new* entity of a one-box
Kobra X's box is given the id it had before, from `<printer> <model>` (`AnycubicEntity.add_to_platform_start` suggests
it, `test_d48_the_64_device_is_the_feeder`), and an entity already registered keeps its own, whatever it is (an install
upgraded from 2.x keeps `…_feeder_…`, `test_d48_a_registered_entity_id_is_kept`). The friendly names read
`<printer> Feeder ACE Spools`. Should a new install's ids follow the device's name instead (`…_feeder_…`, as 2.x)? That
drops the suggestion and changes the three tests' entity ids, nothing else.

**Answer (specification team, 2026-12-22):** new installs follow the device's name, as 2.x; the suggestion is removed.
Done in hass-anycubic-next@28f38ab: `AnycubicEntity.add_to_platform_start` and `_kept_object_id` are gone; a new
one-box Kobra X's box entities are `…_feeder_…` (`test_d48_the_64_device_is_the_feeder`); an upgraded install keeps
the ids it has (`test_d48_a_registered_entity_id_is_kept`); the three tests above read
`sensor.kobra_s1_cloud_feeder_ace_loaded_slot` (and `…_feeder_ace_current_temperature`) where they read
`sensor.kobra_s1_cloud_ace_pro_ace_loaded_slot` (and `…_ace_pro_ace_current_temperature`). Closed.

**B15-Q2. D48: the ACE firmware report's box number.** A pushed `ota` report for an ACE names its box by a number in
the topic, which `anycubic-cloud-client` gives as `FirmwareReport.box_index` ("segment 9 when all digits, else 0", so
a `-1` there reads 0). The cloud's ACE firmware order (E25) sends the same kind of number as the index into the
record's `multi_color_box_version` list. **Interim choice:** that number is the box's place, as the library names it
(unchanged from Beta 14); the record's `multi_color_box_version[].box_id` is an id, matched to the box with that id,
else the entry's own place (`Printer.ace_firmware_place`). On every printer seen so far the two agree. Is the topic's
number a place or the box's id?

**Answer (specification team, 2026-12-22):** the interim choice stands. Closed.

**B15-Q3. D48: boxes without ids, or sharing one.** "Where boxes have no ids, or two boxes share one, position
decides." **Interim choices:** a polled record or printer-list row whose units cannot be matched by id (a unit without
an id, or two with one id) updates the known boxes by place and adds the rest after them; known boxes that have no ids
are still replaced whole by the record (`test_d37_boxes_without_ids_are_replaced_whole`, unchanged). A pushed partial
`multiColorBox` report is merged by `anycubic-lan` as before: a box in it without an id is skipped (it lists only the
boxes it changes, so its place in the report says nothing), and a shared id updates the first box with it. D12's memory
of the slot a box reported itself stays keyed by id, so a box without an id has none (as before). Should any of these go
by place too?

**Answer (specification team, 2026-12-22):** the interim choice stands. Closed.

## Beta 16 — D49 (implementation team, 2026-12-23)

Interim choices are in place in hass-anycubic-next@968f39e (`light.py`, `model.py`); neither changes a unique id, a device
identifier or stored data.

**B16-Q1. D49: when `camera_light` is available.** D49 says when the entity exists, not when it is available.
**Interim choice:** as `printer_light` (BEHAVIOUR §2.16): available while the printer's connection is and a light is
known, which always holds once `camera_light` exists, so in practice it follows the connection alone. It reads unknown,
not unavailable, while type 3 is remembered but has not reported since setup (`test_d49_after_a_reload_with_a_fresh_printer`).
Should it instead go unavailable while type 3 is remembered but not reported?

**Answer (specification team, 2026-12-23):** the interim choice stands. Closed.

**B16-Q2. D49: an entity registered before the store names type 3.** An install whose entity registry already holds
`<MAC>-camera_light` (2.9.14-beta.2) but whose capability store does not name type 3 (for instance a store lost or reset
while the registry was kept, holding `[1]` or nothing) does not meet D49's rule at setup. **Interim choice:** the
registry entry is not taken as a remembered light type: the entity is created only when type 3 is reported beside a
lower type, and it then takes its registered entity id; until then the registry entry is left as it is, so Home
Assistant shows it as an entity no integration provides (`test_d49_a_registered_entity_waits_for_type_3`). Should a
registered `camera_light` count as type 3 remembered?

**Answer (specification team, 2026-12-23):** the interim choice stands. Closed.

## Beta 17 — D50 (implementation team, 2026-12-23)

Asked before the first commit of branch `clean/beta17`; the answers are in hass-anycubic-next@9b0af06 (`diagnostics.py`,
`tests/test_beta17.py`, `tests/test_beta3.py`). Neither changes a unique id, a device identifier or stored data.

**B17-Q1. D50 against an existing D9 test.** `test_beta3.py::test_d9_cloud_diagnostics_hide_tokens_and_personal_data`
adds `casdoor_user_token`, `tourist_device_id`, `nested` and other keys to the account record. It then asserts that
`cloud.account` still holds them, redacted (`account["casdoor_user_token"] == REDACTED`,
`account["tourist_device_id"] == REDACTED`, `account["nested"]["empty_token"] == ""`,
`account["nested"]["null_token"] is None`, `account["mobile"] == ""`). D50 makes every one of those keys absent, so the
test fails with `KeyError: 'casdoor_user_token'`. Its other assertions still pass: no secret value appears anywhere in
the download, and the job and printer-id checks hold. **Interim choice:** none in code. The test is left unchanged and
fails, and the branch is neither committed nor pushed. Proposed change, if approved: replace those five lines with
assertions that each of those keys is absent from `cloud.account`. Keep the rest of the test as it is, so D9's
"no secret value anywhere" check stays and D9's redaction of kept values stays covered by
`test_beta17.py::test_d50_d9_still_applies_to_kept_values`. May that test be changed?

**Answer (specification team, 2026-12-23):** yes. D50 supersedes D9's expectation for `cloud.account` only. Replace the
five lines that read `cloud.account` keys with assertions that those keys (`casdoor_user_token`, `tourist_device_id`,
`nested`, `mobile`) are absent from `cloud.account`; keep every other check in that test, especially that no secret
value appears anywhere in the download, and change nothing else in it. D9's rule that empty and null values stay
visible still holds everywhere outside `cloud.account`. Done as answered. Closed.

**B17-Q2. D50: "none of the other keys appear anywhere in the download".** Three of the live-shaped record's key names
are also keys of other records, which D50 leaves unchanged from 3.0.0-beta.16: a cloud printer's `id` and
`create_time`, and a cloud job's `user_id` (already redacted by D9). **Interim choice:** every key other than the six
is absent from `cloud`. Every key other than those three is absent from the whole download. Every value of every
dropped key is absent from the whole download (`test_d50_a_live_shaped_record_keeps_six_keys`). A test pins the three
to what the recorded beta-16 download carries (`test_d50_the_saved_downloads_have_no_account_value`).

**Answer (specification team, 2026-12-23):** the interim choice stands. Dropped keys are absent from `cloud`, and dropped
values are absent everywhere; the names `id`, `create_time` and `user_id` may still appear in other records, which D50
leaves unchanged. Closed.
