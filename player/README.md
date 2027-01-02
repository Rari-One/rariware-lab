# RariWare Lab Player

Watch a swallow lift off carbon paper, hear a moon cross a galaxy, or open an experiment of your own. Lab Player is available as a portable application for Windows x64 and Linux x64, and can also be built from source on macOS. Each artwork brings its own pictures, timing and optional music in a single `.rwl` file. Everything plays offline.

This engineering build also supports experimental [Lab source](LAB-SOURCE.md). Make an animated light with a text editor and optionally pack an existing Ogg or PCM loop. The v0.4.0 downloads below support .rwl only.

## Open the player

Lab Player v0.4.0 supports larger grids, longer loops, optional Ogg Vorbis audio and six additional celestial glyphs. Existing v0.3.1 artworks remain compatible. Neither Python nor an external audio encoder is required to play a packaged artwork. See the [package limits](PACKAGES.md#limits-in-version-1).

Download the [v0.4.0 showcase](https://github.com/Rari-One/rariware-lab/releases/tag/lab-player-v0.4.0) for your operating system and its [SHA256SUMS.txt](https://github.com/Rari-One/rariware-lab/releases/download/lab-player-v0.4.0/SHA256SUMS.txt). Each archive contains the player and seven artworks. The source archives are for building from code.

### Windows x64

1. Download the [Windows x64 ZIP](https://github.com/Rari-One/rariware-lab/releases/download/lab-player-v0.4.0/LabPlayer-Showcase-Collection-windows-x64.zip). In PowerShell, open the download folder and run `Get-FileHash .\LabPlayer-Showcase-Collection-windows-x64.zip -Algorithm SHA256`. Compare the full hash with the Windows entry in `SHA256SUMS.txt`. Continue when they match.
2. In File Explorer, choose **Extract All**. Open the extracted collection folder and double-click **LabPlayer.exe**. Keep the executable and its `artworks/` folder together.
3. The executable is unsigned. If Windows SmartScreen displays an unfamiliar-publisher warning, **More info** shows the program details. Choose **Run anyway** only if you trust the download.

### Linux x64

Download the [Linux x64 archive](https://github.com/Rari-One/rariware-lab/releases/download/lab-player-v0.4.0/LabPlayer-Showcase-Collection-linux-x64.tar.gz). From a terminal in the download folder, run:

```sh
sha256sum --ignore-missing -c SHA256SUMS.txt
```

Look for `LabPlayer-Showcase-Collection-linux-x64.tar.gz: OK` before extracting and launching:

```sh
tar -xzf LabPlayer-Showcase-Collection-linux-x64.tar.gz
cd LabPlayer-Showcase-Collection-linux-x64
./lab-player
```

The archive preserves execute permission. If a file manager loses it while copying the folder, run `chmod +x lab-player` in the extracted folder. The portable player can launch directly. The optional desktop entry and application icons are in `branding/` for desktop packagers.

**Linux compatibility.** Use a glibc-based x86-64 desktop with OpenGL graphics and an X11 display. XWayland is expected to provide the display on Wayland desktops. For sound, use PulseAudio or PipeWire with PulseAudio compatibility. Physical desktop launcher icons, PipeWire playback and Wayland configurations still need direct testing. ALSA-only audio is unverified. The executable imports unversioned glibc symbols. A minimum working glibc version has not been established.

## Release history

[Lab Player v0.4.0](https://github.com/Rari-One/rariware-lab/releases/tag/lab-player-v0.4.0) adds larger grids, up to 1,800 frames within the package limits, Ogg Vorbis playback, six celestial glyphs and two one-minute showcase pieces. The package format remains version 1.

[Lab Player v0.3.1](https://github.com/Rari-One/rariware-lab/releases/tag/lab-player-v0.3.1) shipped on December 18, 2026 with **Display Layout** and the **L** shortcut. It runs existing version 1 packages without conversion. See [all releases](https://github.com/Rari-One/rariware-lab/releases) for earlier versions.

## Follow a drawing back to its source

Choose **Carbon Paper**. A swallow lifts off a blue impression as a cut travels across the paper. Press **Space** to pause. Click the second tick on the timeline. The picture jumps to frame 8, and **Follow** highlights line 150 of `source/carbon.go`. At 20 frames per second, that frame begins 0.4 seconds into the piece. Press **period** to advance one frame or **comma** to step back.

Each tick marks a passage the artist chose. Drag the timeline to preview frames in silence. Release it to resume if the piece was playing. Follow starts on for works with markers. Scroll the source or click **File** to read at your own pace. Click **Follow** to return to the passage for the current frame.

## Find your way around

- Click a title, or press `[` and `]` to move between works. **F** fills the window with the artwork. The exit hint fades as you watch. Move the pointer or use a playback key to reveal it. **F** or **Escape** returns to the regular view. **R** restarts the piece.
- Drag the library’s right edge to give long titles more room. Drag it to the left edge to hide the library. **Tab** opens or closes it.
- Open **Controls** for the keyboard shortcuts, timeline gestures and file drop. **F1** also opens it in Art view. **T** switches between the Lab and IDE themes. IDE gives the viewer a black background and changes the source text colors.
- For pieces with sound, use your system’s sound output and volume controls.
- Click **Display Layout** (**Layout** in narrow windows) or press **L** to cycle through **Auto**, **Portrait** and **Landscape**. Auto starts each session. It puts source beside tall artwork when there is enough room and below it otherwise, including for square work. Portrait keeps source on the right and narrows the library if needed. Landscape keeps source below. Drag the divider to adjust the space.
- The layout applies across works until you change it or quit. Switching keeps the picture in proportion and playback running from the same position. Library groups and exported frames follow the artwork’s original dimensions. On vertical works, **G** shades the parts of the frame that short-form video apps cover with their own controls. Vertical works are listed under **Vertical** at the end of the library.

Compare [Auto with Glass & Grain](screenshots/auto.png), [Portrait with Carbon Paper](screenshots/portrait.png) and [Landscape with Glass & Grain](screenshots/landscape.png). The names describe the arrangement of the panes. The artwork stays upright.

## Record a clean view

Select **Kelp Light** under **Vertical**. Use **G** to preview safe zones, then press **F11** for fullscreen capture (**Ctrl+Cmd+F** on a Mac). The player hides the cursor, guide, controls, messages and exit hint, even while you move the mouse or restart with **R**. Press **F11**, **Ctrl+Cmd+F** or **Escape** to return to the regular window.

In your screen recorder, select the player, turn off cursor capture and crop any surrounding margins. The player fits the entire grid without stretching it. Kelp Light uses a 540 × 954 grid in pixels, slightly wider than 9:16. For an exact 1080 × 1920 canvas with six pixels of padding above and below, use frame export.

## Open another artwork

Drop a local .rwl onto the window. This engineering build also accepts .lab.txt and .labp in the same groups, using the pixel canvas for orientation. Source works fill spare places after v1 discovery. The player reads the file where you dropped it from and remembers its path until you quit. If you select that title again, the player reads the same file again. To keep a work in the library across launches, copy it into `artworks/` beside the executable. At startup the library shows wide and square works first, followed by **Vertical**, in filename order within each group. The showcase contains the seven works listed below.

Released v0.4.0 validates packages at startup. This engineering branch lists titles before checking the contents. If a work fails to open, the current work keeps its playback state. Select the **[Retry]** card to try again, or use the bracket keys to move past it. The player tries up to three works automatically at startup. If it stops, choose a title yourself. For very large folders, press Enter when prompted to continue scanning.

You can also open a file from PowerShell. After building from the repository, try this from the `player/` folder:

```powershell
.\LabPlayer.exe ..\long-way-round\long-way-round.rwl
```

On Linux, the equivalent command from that folder is `./lab-player ../long-way-round/long-way-round.rwl`.

The engineering console build accepts `-silent` before an optional artwork path to start without a sound device. If device initialization fails, relaunch with that option. [Build and playback instructions](LAB-SOURCE.md#get-the-engineering-player).

## How the player keeps time

In a v1 .rwl work, a frame is a grid of characters. Each cell holds one character and its ink color. In [main.go](main.go), `paint` compares the current frame with the last one and redraws the cells that changed. The player draws Braille dots, vertical fractional blocks, and six celestial symbols (`✦`, `✧`, `✴`, `❖`, `★`, `☆`) directly. It uses the bundled JetBrains Mono font for ordinary text.

For a silent work, elapsed time determines which frame to draw. For a work with music (`audio.pcm` or `audio.ogg`, decoded to 48 kHz stereo PCM at load time), the audio position supplies that time. Read `seekFrame` in [transport.go](transport.go) to see how the player finds the first audio sample in a frame. Then look at `activeMarker` in [ui.go](ui.go) to see how the frame number selects the passage to highlight. The player displays the packaged source as text. Playback runs offline, and the player keeps the library additions and viewing preferences in memory.

Lab source works use a pixel canvas. The built-in painter draws the requested frame from validated shapes and tracks. The [source guide](LAB-SOURCE.md) explains timing, native frame previews and sound.

## Export a work as video frames

**Use an empty folder dedicated to this export.** Before writing any frames, the player deletes existing regular files in that folder named `frame-NNNN.png` (exactly four digits), `audio.wav` or `export.txt`, even if another program created them. A shorter export removes extra frames and a silent export removes the previous audio. If export fails, deleted files are not restored.

The player can write any work's frames as PNG images and its sound as a WAV file, ready to be joined into a video. From the extracted collection on Linux:

```sh
./lab-player -export artworks/kelp-light.rwl kelp-frames
```

On Windows, use `.\LabPlayer.exe -export artworks\kelp-light.rwl kelp-frames` and wait for `export.txt` to appear in the folder. Export opens no window and plays nothing. The report lists the frame rate, dimensions and optional audio. Import the numbered PNGs at that rate and align the WAV with frame zero. See [Vertical works for Reels and Shorts](PACKAGES.md#vertical-works-for-reels-and-shorts) for sizes and details.

## Make your first artwork

Try the [two-frame recipe and package reference](PACKAGES.md), or explore one of the Lab experiments below. Each has its own directory at the repository root with source, a README, and instructions to regenerate its playable package.

| Piece | Material | Study |
| --- | --- | --- |
| [Carbon Paper](../carbon-paper/) | Go, silent | Eight-dot engraving and a traveling impression |
| [Umbra Choir](../umbra-choir/) | Python, stereo | A single score drives stars and ringing glass |
| [The Twenty-Fifth Window](../twenty-fifth-window/) | Python, stereo | Layered scenery and beat-driven lights |
| [Endpaper Tide](../endpaper-tide/) | JavaScript, silent | Combed ribbons of pixel color |
| [Kelp Light](../kelp-light/) | Python, stereo | Vertical kelp forest with musical bubbles |
| [Leadlight](../leadlight/) | Python, Ogg Vorbis | A boat crosses a stained-glass sea |
| [The Cartographer's Sky](../the-cartographers-sky/) | Python, Ogg Vorbis | A quill maps stars in time with a celesta |

## Build and share

From the repository root, run `python -I player/build_package.py --check` to validate the packages. The [Lab Player packages workflow](../.github/workflows/packages.yml) also tests the Python checker, builds packages from bundles and gallery exports, runs Go vet and tests the loader and display behavior. The Python checker validates Ogg structure; the player verifies actual decoding and duration. From `player/`, run `go test -count=1 .` to test the committed packages. To include locally generated packages in the loader tests, set `RWL_DIR` to their directory before testing. The layout tests use rendered dimensions, so contributors can add portrait works without editing a filename list.

For a Windows x64 build, install the Go toolchain specified in [go.mod](go.mod). The player uses Ebitengine v2.10.6 for the window, graphics, input and audio, `github.com/jfreymuth/oggvorbis` v1.0.5 and `github.com/jfreymuth/vorbis` v1.0.2 (both MIT) for pure-Go Ogg Vorbis decoding, and the Go image library (golang.org/x/image v0.48.0) to load the font and draw text. Go downloads missing modules into its cache. For the Windows executable icon, install the build tool once with `go install github.com/akavel/rsrc@v0.10.2` and put the Go binary directory on your PATH. The generation step writes `player/icon_windows_amd64.syso`, which Go links into the executable. From the repository root, run these commands in Windows PowerShell to test the player and write the executable to player/LabPlayer.exe.

```powershell
cd player
$env:GOOS = "windows"
$env:GOARCH = "amd64"
$env:CGO_ENABLED = "0"
go generate .
go test .
go build -trimpath -ldflags "-s -w -H windowsgui" -o LabPlayer.exe .
.\LabPlayer.exe
```

On a Linux x64 build machine with the same Go toolchain, run these commands from the repository root:

```sh
cd player
CGO_ENABLED=0 go test ./...
GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o lab-player .
./lab-player
```

On a Mac, with Apple Silicon or Intel, build from source in Terminal. There is no macOS release, and a player you build yourself opens without Gatekeeper's prompts for downloaded apps. Install Go from [go.dev/dl](https://go.dev/dl/): the macOS ARM64 installer for Apple Silicon, or x86-64 for Intel. Any recent Go fetches the version in go.mod on first use. Clone the repository into your home folder rather than Desktop or Documents, which macOS protects and may sync to iCloud. If `git` asks to install the Command Line Tools, accept and run the command again. From the repository root:

```sh
cd player
CGO_ENABLED=0 go test ./...
CGO_ENABLED=0 go build -trimpath -o lab-player .
./lab-player ../departures/departures.rwl
```

On a MacBook, F11 controls volume and Fn+F11 shows the desktop, so use **Ctrl+Cmd+F** for clean fullscreen. The [packages workflow](../.github/workflows/packages.yml) builds and tests the player on macOS too, and exports a work headless as a smoke test.

The v0.4.0 showcase keeps the five works from v0.3.1 and adds Leadlight and The Cartographer's Sky. To reproduce it, start with the four packages in `player/artworks/` and copy `kelp-light/kelp-light.rwl`, `leadlight/leadlight.rwl` and `the-cartographers-sky/the-cartographers-sky.rwl` into the staged `artworks/` folder. For a new portable distribution, select the collection with the maintainer and verify each selected package using the target player. Put the executable, `artworks/`, the [dependency notices](notices/), the [MIT license](../LICENSE), the platform’s branding assets and a short `README.txt` with installation instructions in one collection folder. Use a ZIP for Windows and a gzip-compressed tar archive for Linux, with the Linux executable set to mode 0755. Provide SHA-256 checksums for the final archives.

The [identity assets](identity/README.md) include the SVG masters, Linux desktop icon and instructions for regenerating the artwork.

Discuss changes to the player with the maintainer before submitting them. In a pull request, explain what changed, how to try it, what the viewer should see or hear, and what you tested. For playback changes, try both a silent piece and a piece with sound. The [contribution guide](../CONTRIBUTING.md) describes review and distribution permissions.

Viewing controls, library and themes

Made with: GPT-6 (OpenAI), using Codex

Version 1 vertical grid parity, Ogg Vorbis audio and procedural celestial glyphs

Made with: Gemini (Google), using Antigravity
