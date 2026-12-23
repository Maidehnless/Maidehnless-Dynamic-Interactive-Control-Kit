# D.I.C.K — Dynamic Interactive Control Kit

**A customisable Spotify now-playing overlay and Twitch song request integration for OBS Studio.**

D.I.C.K uses Spicetify to communicate with your Spotify desktop client through a lightweight local bridge. Display your currently playing track, personalise your overlay and let viewers queue songs through Twitch chat or channel point redemptions.

No Spotify Premium subscription, developer account or Spotify API credentials are required. Normal Spotify account and playback restrictions still apply.

> **Early development — v1.0.5**
>
> This is an early public build. Bugs, compatibility issues and breaking changes should be expected, particularly after Spotify, Spicetify or Streamer.bot updates. Test your setup before going live.

## v1.0.5 changes

- Separate 90-second connection tolerance from 12-second metadata freshness; native WebSocket ping/pong and independent extension heartbeats preserve sessions during delayed Spotify timers.
- Requests arriving while disconnected wait up to 10 seconds for a request-capable extension, then dispatch once. Already-dispatched requests are never replayed.
- The overall request budget remains within the existing 25-second Streamer.bot HTTP timeout (a longer reconnect leaves less time for Spotify lookup and queue confirmation). No Streamer.bot reimport is required.
- Improved logs for heartbeat gaps, extension release, connection duration, reconnections and request wait times. Authentication and request ledger remain unchanged.
- Reinstall the extension after copying the files so both the bridge and Spotify use the new connection logic.

## v1.0.4 changes

- Added the moderator-only `?sr_fix` restart command to the Streamer.bot import. The local import generator configures the restart launcher using the actual D.I.C.K folder.
- Fixed the v1.0.3 startup logger name collision.
- First launch creates missing settings files automatically. Existing configurations and styles are not shipped with releases or overwritten on normal startup. New fields use defaults without replacing existing preferences.
- Added a repository `.gitignore` for local settings, designs, generated imports, logs and Python environments.

## v1.0.3 changes

- Rotating bridge diagnostics for connection, request dispatch, lookup, queue results and HTTP failures.
- A timeout prevents a stalled Spotify queue call from blocking subsequent requests indefinitely. A timed-out queue operation is uncertain and is never automatically retried.
- Silent `Restart Bridge.vbs` with shutdown and reconnection verification.
- GitHub link in the D.I.C.K menu and clearer Streamer.bot error reporting.

## Requirements

| Software | Required for |
| --- | --- |
| Windows (64-bit) | The local bridge and Windows launch scripts |
| Spotify Desktop | Music playback; the web player is not supported |
| [Spicetify](https://spicetify.app/docs/getting-started) | **Mandatory for all installations.** D.I.C.K is a Spicetify extension and will not function without it. |
| [Python 3.12 (64-bit)](https://www.python.org/downloads/release/python-31210/) | Running the bridge and installing its dependencies; the `py -3.12` launcher must be available |
| [OBS Studio](https://obsproject.com/) | Displaying the overlay; OBS 28 or later for automatic dimension synchronisation |
| [Streamer.bot](https://docs.streamer.bot/get-started/installation) | **Required only for viewer song requests** or optional automated bridge control. The import was built from a Streamer.bot 1.0.7 export. |

Your Twitch account must already be connected to Streamer.bot if you intend to use song requests. Channel point requests also require access to Twitch channel points.

## Installation

1. Download and extract D.I.C.K to a permanent, writable folder. Keeping it inside your Streamer.bot directory is fine, but not required.
2. Ensure Spotify Desktop, Spicetify and Python 3.12 are installed and working.
3. Run **`Install Extension.bat`** and confirm the installation. It creates a private Python environment, installs the bridge dependencies, installs the D.I.C.K extension and applies Spicetify. Spotify may restart.
4. Open Spotify and select **Profile menu → D.I.C.K Overlay**.
5. Confirm that the local bridge is connected, then select a banner style.
6. Play a song and proceed to the OBS setup below.

Keep the D.I.C.K folder in the same location after installation. If you move it, rerun the installer and update any Streamer.bot actions that reference a launcher path.

### Running the bridge

Spotify and the local bridge must both be running for the overlay and requests to function.

| File | Function |
| --- | --- |
| `Launch Spotify + Bridge.vbs` | Launch Spotify and start the local bridge. Recommended for everyday use. |
| `Start Bridge.vbs` | Start the bridge while Spotify is running. It closes automatically after Spotify exits. |
| `Start OBS Bridge.vbs` | Run the bridge in OBS-dependent mode. It closes when either OBS or Spotify exits. |
| `Stop Bridge.vbs` | Request a graceful shutdown of the bridge. |
| `Restart Bridge.vbs` | Stop and restart the bridge, then check that Spotify reconnects. Defaults to Spotify-only lifecycle mode; optionally pass `--require-obs`. |
| `Remove Extension.bat` | Remove the D.I.C.K extension and stop the bridge. |

The bridge runs silently without a tray icon. It has a startup grace period and checks for required programs periodically, so shutdown is not instantaneous. The first successful launch determines the current bridge mode.

Opening Spotify normally does **not** start the bridge. Spicetify cannot reliably launch external Windows programs directly; use the supplied launchers or the optional Streamer.bot automation described below. Spotify's D.I.C.K menu can stop an already connected bridge.

## Configuring D.I.C.K in Spotify

Open the Spotify profile menu and select **D.I.C.K Overlay**.

### Overlay editor

Select a built-in or custom style from the dropdown. Use **Customise** to open the visual editor or **Developer** to edit the overlay's HTML, CSS and JavaScript.

- 19 built-in templates with adjustable fonts, colours, dimensions, artwork and backgrounds.
- Text can shrink to fit, be clipped or scroll and repeat.
- Optional spinning circular artwork and configurable reveal, hide and song-change transitions.
- Undo/redo and design import/export.
- Save custom designs separately from built-in presets. Existing custom designs can be replaced after confirmation.

Custom styles are stored in `styles/custom/`. Changes made in the editor are applied to OBS when saved and activated.

### Behaviours

| Setting | Description |
| --- | --- |
| **Hide when paused** | Hides the banner after playback is paused (with a short grace period). Enabled by default. |
| **Enable viewer song request** | Allows the bridge to accept song requests from Streamer.bot. Disabled by default. This is the master switch for both request methods. |
| **Use Windows media fallback** | Uses Windows media session information if Spotify metadata becomes unavailable. Leave disabled unless song information stops updating; fallback metadata can be less complete. |

Click **Save behaviours** after making changes.

## OBS setup

### Add the overlay

1. In OBS, add a **Browser Source** to your scene.
2. Enter the following URL, or use **Copy URL** in Spotify's D.I.C.K menu:

   ```text
   http://127.0.0.1:8787/overlay
   ```

3. Set the browser source width and height to the banner's displayed pixel dimensions. Keep its background transparent.
4. Position the banner in your scene and check that the current song appears.

### WebSocket integration (recommended)

OBS WebSocket, rather than a public webhook, is used to synchronise the dimensions and rendering quality of D.I.C.K's browser source.

1. In OBS, open **Tools → WebSocket Server Settings**.
2. Enable the WebSocket server and keep authentication enabled. Note the port (normally `4455`) and password.
3. In Spotify, open **D.I.C.K Overlay → OBS Integration**.
4. Enable **Automatically synchronise OBS dimensions**.
5. Enter the OBS WebSocket port and password, and choose your D.I.C.K browser source or leave auto-detection enabled.
6. Enable **Preserve banner centre and keep on canvas** if you want new banner sizes to remain near their original position.
7. Select your render quality (2× is recommended initially), then click **Save OBS settings**.

D.I.C.K will adjust supported browser sources as the selected style changes. Higher render quality increases the browser's pixel resolution while compensating the OBS scene-item scale to preserve the visible size. Cropped, bounded or otherwise unsupported transforms may prevent quality changes; locked and grouped items may restrict automatic repositioning. Read the integration status to confirm the actual settings.

The overlay can also be used without WebSocket integration, but its dimensions must then be updated manually. See the [OBS WebSocket documentation](https://obsproject.com/kb/remote-control-guide) for more information.

## Streamer.bot setup (optional)

Skip this section if you only want the now-playing overlay.

### Import the preconfigured actions

1. Open Streamer.bot and back up your existing configuration.
2. Click **Import** on the toolbar.
3. Drag `StreamerBot-Setup/DICK-StreamerBot-Import.txt` into the Import String box, or paste its complete contents.
4. Review the imported items and any overwrite options, then click **Import**.
5. In Spotify, enable **Enable viewer song request** and click **Save behaviours**. Start playback and ensure the bridge is connected.
6. In Streamer.bot, review the imported commands and enable the ones you want. They are disabled by default. Disable any old commands using the same aliases to avoid duplicate requests.

The import includes seven actions, four command definitions and a shared blocking queue called **D.I.C.K — Song Requests**. Both request methods use this queue to prevent overlapping operations.

**Recommended if you want the restart command:** run `StreamerBot-Setup/Generate Local Import.bat`, select your `Streamer.bot.exe` and save the generated import. It configures C# assembly references and the restart launcher path based on the D.I.C.K installation folder. Import that file instead of the portable template. Keep the three setup files together inside D.I.C.K. If you move D.I.C.K, regenerate the import or update the restart action's path manually.

Existing users: import only the new SR Bridge Fix action and command if you already configured the other actions. Keep the existing D.I.C.K queue, reward bindings and command permissions; review import overwrite options carefully.

### Twitch chat commands

| Commands | Function | Default permissions |
| --- | --- | --- |
| `!sr`, `!songrequest`, `!queue` | Queue a requested song | Everyone |
| `?sr`, `?songrequest`, `?queue` | Toggle chat-based song requests on/off | Broadcaster and moderators |
| `%sr`, `%songrequest`, `%queue` | Toggle channel point song requests on/off | Broadcaster and moderators |
| `?sr_fix` | Restart the local bridge (90-second global cooldown) | Broadcaster and moderators |

**Request examples:**

```text
!sr After Dark Mr. Kitty
!songrequest Admit It Eazy Mac
!queue <Spotify track link>
```

Direct Spotify track links and text searches are supported. Album, playlist and shortened links are not supported. Successful requests are added to the Spotify queue rather than replacing your current playlist.

The default chat request cooldown is **10 seconds globally** and **5 minutes per user**, shared across aliases. These permissions and cooldowns can be changed in Streamer.bot.

The moderator commands toggle their respective request method each time they are used; they do not need an additional on/off argument. They do **not** change Spotify's master viewer song request setting. The master setting must remain enabled for requests to work.

### Channel point requests

1. Create a song request reward through Streamer.bot with **text input required**.
2. Open the imported action **D.I.C.K — SR Redemption**.
3. Edit its Reward Redemption trigger, assign your reward and enable the trigger and action. If the unbound trigger is missing, add a new Twitch Reward Redemption trigger.
4. Open **D.I.C.K — SR Toggle Redemption** and assign the same reward to its reward-state sub-action. Retain the **Toggle** operation; enable the sub-action and action.
5. Enable the `%sr` command definition if you want moderators to control the reward.
6. Test a redemption using a song title or direct track link.

The supplied redemption code has automatic point management enabled: successful requests are fulfilled and definite rejections are refunded for supported Streamer.bot-managed rewards. Ambiguous results are not automatically refunded. Review this behaviour and set `AutoManagePoints = false` in the C# action if you prefer to manage redemptions yourself.

### Optional: automatically start the bridge with OBS

The imported **D.I.C.K — Start OBS Bridge** action uses the local Windows protocol registered by the installer.

1. Configure your [OBS connection in Streamer.bot](https://docs.streamer.bot/guide/stream-apps/obs-studio).
2. Add an **OBS Connected** trigger to the imported start action and select your OBS connection.
3. Ensure Spotify is running, or start it within the bridge's startup grace period.

If the protocol launcher fails, replace its C# sub-action with **Core → System → Run a Program**:

- Program: `C:\Windows\System32\wscript.exe`
- Arguments: the full path to `Start OBS Bridge.vbs`, enclosed in quotes.
- Do not wait for the program to finish.

The imported stop action is available for manual shutdown. No automatic stop on a momentary OBS WebSocket disconnection is configured.

### Moderator restart command

The imported **SR Bridge Fix** action and `?sr_fix` command restart the bridge without closing Spotify. The command is disabled initially, restricted to moderators (and broadcaster) and has a 90-second global cooldown. It uses the existing D.I.C.K blocking request queue and waits up to 75 seconds.

Generate the local import as described above to automatically configure the launcher. If using the portable import directly, edit its Run a Program sub-action before enabling the command:

- Target: `C:\Windows\System32\wscript.exe` (adjust for your Windows installation).
- Working Directory: your D.I.C.K installation folder.
- Arguments: the full quoted path to `Restart Bridge.vbs`.
- Wait maximum: 75 seconds.

To preserve OBS-required lifecycle behaviour, append `--require-obs` after the quoted path. The launcher will not start a second bridge if shutdown cannot be confirmed. It does not restart Spotify or replay requests. Check `bridge-restart.log` for the result.

## Troubleshooting

These are common potential problems with an early build. Check the simplest fixes first.

| Issue | Potential fix |
| --- | --- |
| D.I.C.K is missing from Spotify | Verify Spicetify works with your Spotify version, then rerun `Install Extension.bat`. Spotify updates may require an updated Spicetify version and reapplying the extension. |
| Installer cannot find Python | Verify `py -3.12 --version` works, then retry. |
| Bridge disconnected or not launching | Start Spotify, then run `Start Bridge.vbs` manually. Stop any existing bridge before changing its launch mode. |
| Overlay is blank | Confirm Spotify is playing, the bridge is connected and the Browser Source URL is correct. Refresh the OBS source; try unticking Hide when paused. |
| Song or artist information is incorrect | Leave Windows media fallback disabled when normal Spotify data works. Enable it only to troubleshoot missing updates. |
| OBS dimensions or render quality do not update | Check WebSocket authentication, port, selected source and the integration status. Cropping or bounding boxes can prevent scale compensation. Try standard 1× quality. |
| Artwork or transitions are not animating | Check the style's artwork and transition settings, test with an actively playing track or the sample track in the editor, and refresh the OBS source. |
| Song requests are rejected or ignored | Enable and save the master request setting in Spotify, check the bridge, confirm the command is enabled and review its permissions, cooldowns and triggers. |
| Song search does not work | Try a more specific title and artist, open Spotify Search and retry, or use a direct Spotify track link. Spotify client updates may affect search compatibility. |
| Streamer.bot C# compile errors | Generate a local import using `Generate Local Import.bat`. If needed, use **Find Refs** in the C# action to locate the required assemblies (including System.dll, mscorlib.dll and Newtonsoft.Json.dll), then compile and save. |
| Channel point redemption does not trigger | Bind the correct reward, require user input, and enable the reward trigger and action. Check the reward-toggle sub-action points to the same reward. |
| OBS-dependent launcher is unstable | Use `Start Bridge.vbs` instead. The OBS-dependent mode is still experimental. |
| Request outcome is uncertain | Check the Spotify queue before retrying to avoid adding a duplicate. |

The bridge also provides `tools/Test Song Request.bat` to test requests. **This can really add a song to your Spotify queue.**

## Updating, data and bug reports

To upgrade, stop the bridge, back up your folder, copy the updated files over the existing installation and run `Install Extension.bat` again. The release never includes `settings.json`, `design.json`, `obs-sync.json`, user custom styles or the migration marker. These are created when missing. Keep these files in your existing installation; do not delete the installation folder before extracting an update. Existing settings are read on launch, and missing configuration properties use their defaults. The `.gitignore` protects local data from accidental Git commits (it does not untrack files previously committed). Do not move the Python `.venv`; let the installer recreate it if necessary.

The bridge listens only on localhost (HTTP port 8787 and WebSocket port 8788). No public webhook, port forwarding or external server is required. The local overlay is intended for OBS on the same PC; hosted StreamElements services cannot access your localhost. Do not expose the bridge publicly.

For diagnostics, open `%LOCALAPPDATA%\IntrovertCafeSpotify\`:

- `bridge.log`: UTC-timestamped bridge connections, request IDs, stages and outcomes. Rotates at 1 MiB, retaining three backups.
- `bridge-restart.log`: restart attempts and reconnection results, also rotated.
- `bridge-stop.log`, `bridge-error.log`, `extension-install.log`: shutdown, startup and install errors.

For requests that never reach the bridge, check Streamer.bot's own log for the corresponding request ID and the HTTP/transport error. Existing Streamer.bot users should replace the code in their existing command action with `StreamerBot Song Request - Command.cs` and compile it to obtain improved error messages. For the reward action, use `StreamerBot Song Request.cs`, preserving your preferred `AutoManagePoints` value. Fresh installations can use the updated import. Avoid reimporting over configured reward bindings and commands.

The new diagnostics omit request contents, viewer names, authentication keys and passwords. Do not share the request key, bridge key, OBS password, request ledger or other private files.

Please report bugs through GitHub Issues with the D.I.C.K version, Spotify and Spicetify versions, OBS/Streamer.bot versions where relevant, reproduction steps and any relevant error messages or sanitised logs. Windows-native and client-version-specific behaviour is still being validated.

---

Developed by [Maidehnless](https://www.maidehnless.com).
