# Run on Android, including Pixel 6a / LineageOS

Countercurrent currently uses a local browser dashboard. Termux provides the
Python runtime on your phone; the dashboard and your private data stay on that
phone. No root, computer, game login or paid hosting is required. This is not an
APK, and this launch path has not been tested on a physical Pixel.

## First setup

1. Install **Termux** using the **Download APK** link on its
   [F-Droid page](https://f-droid.org/en/packages/com.termux/).
   Open the downloaded APK and follow Android's installation prompt.
   The [official Termux instructions](https://github.com/termux/termux-app#installation)
   support Android 7 and newer. If you already have Termux, use that installation.
2. In your phone's browser, sign into GitHub and open
   [the project ZIP](https://github.com/Aeacb-1227/countercurrent/archive/refs/heads/main.zip).
   Download it. The repository is private, so signing in is required. The usual
   downloaded filename is `countercurrent-main.zip`; keep it in Downloads.
3. Open Termux. Paste this line and press Enter:

   ```sh
   pkg install -y python unzip
   ```

   Wait until installation finishes and the terminal prompt returns. Then run:

   ```sh
   termux-setup-storage
   ```

   Grant Android's requested storage permission before continuing. This lets
   Termux read the ZIP you downloaded, as documented by
   [Termux](https://github.com/termux/termux-tools/blob/master/doc/termux.1.md.in#accessing-the-storage).
4. Paste this block into Termux:

   ```sh
   unzip -q "$HOME/storage/downloads/countercurrent-main.zip" -d "$HOME" &&
   sh "$HOME/countercurrent-main/scripts/start-android.sh"
   ```

   The launcher opens your browser. If Android does not switch apps, open
   [http://127.0.0.1:8765](http://127.0.0.1:8765) in your phone's browser yourself.
   Keep Termux running while using the dashboard. In Team Lab, **Load fictional
   example** gives you a labeled software demonstration; it is not team advice.

## Try a small experiment

After **Load fictional example**, keep **Review a submitted team** and set
**Candidate budget** to **2** for a small first run. In **Counterplay battery**,
you can select **Visible typing · protect shields** or **Visible typing ·
preserve shields** for either side. Selecting more policies increases the work.
Tap **Run full-team comparison**; completed cells
remain cached if you cancel. These fictional cases are software demonstrations,
not recommended teams or estimated ladder win rates.

For your own hypothetical builds, expand **Optional IVs** under each member.
Enter all three values, or leave all three blank for source reference IVs.
Core members with explicit IVs also require **Lock moves**. There is no need to
edit JSON for your own team's IVs; opponent scenarios still use explicit JSON.

## Open it again

Open Termux and paste:

```sh
sh "$HOME/countercurrent-main/scripts/start-android.sh"
```

To stop it, return to Termux and press its **CTRL** key, then **C**.
If the port is already in use, stop the previous instance. You can also choose
another port with `sh "$HOME/countercurrent-main/scripts/start-android.sh" --port 8766`.

## If setup fails

- **ZIP not found:** check the download finished and its actual filename. If
  Android added `(1)` to the filename, rename it to `countercurrent-main.zip` in
  your Files app. Try the direct ZIP link while signed into GitHub.
- **Permission denied in Downloads:** grant Termux storage permission in Android
  Settings, then run `termux-setup-storage` again. Unzip into Termux's home as
  above; the app's private records do not belong in shared Downloads.
- **python: command not found:** the launcher uses `python` when it is on PATH and otherwise `python3`. Install Termux's Python package if neither name exists. Python 3.12 or newer is required.
- **Browser cannot connect:** restart the launcher in Termux. Android may stop a
  background process. The loopback address refers to the device running the
  server; a dashboard started in a ChatGPT workspace cannot be reached at that
  address from your phone.
- **Extraction asks whether to replace files:** this folder already exists.
  For a deliberate code update, stop the server, download a fresh ZIP, then run
  `unzip -q -o "$HOME/storage/downloads/countercurrent-main.zip" -d "$HOME"` and
  restart. Private records live separately in
  `~/.local/share/countercurrent`; updating source does not delete them.

After the initial runtime/source download, the dashboard uses bundled data
offline. It does not establish live move availability, verified competitive
rankings or human win probabilities. See [delivery status](DELIVERY_STATUS.md).
