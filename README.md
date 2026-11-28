# radiofx

`radiofx.py` processes a live microphone through the Codec2 speech codec and a
300-3000 Hz band-pass filter, then sends the result to a virtual audio output.

## Run from source

```powershell
python -m pip install -r requirements.txt
python radiofx.py --list
python radiofx.py --in "Microphone" --out "CABLE Input"
```

## Standalone executable

The executable is built with PyInstaller. It bundles Python, NumPy, SciPy,
PyCodec2/Codec2, and PortAudio, so the target machine does not need Python or
those Python packages installed.

Build on each target OS (do not cross-compile):

```powershell
# Windows
python -m pip install -r requirements.txt
python -m PyInstaller --clean --noconfirm radiofx.spec
dist/radiofx.exe
```

```bash
# Linux or macOS
python -m pip install -r requirements.txt
python -m PyInstaller --clean --noconfirm radiofx.spec
./dist/radiofx
```

The `build-release.yml` workflow builds Windows x64, Linux x64, macOS x64,
and macOS arm64 artifacts. It creates or updates a GitHub release whose tag is
the full commit SHA and includes the archives plus `SHA256SUMS.txt`.

The `dist/radiofx` bundle still uses the host operating system's audio drivers.
Windows virtual audio devices such as VB-CABLE or Voicemeeter, Linux PulseAudio/
PipeWire virtual sinks, and macOS virtual audio devices must still be installed
and configured separately. macOS builds may require the user to remove the
quarantine attribute or approve an unsigned application in Privacy & Security.
