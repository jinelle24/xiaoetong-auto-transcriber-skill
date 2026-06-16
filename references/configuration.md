# Configuration Notes

Use this reference when the one-click script cannot acquire Xiaoetong media.

## Downloader Location

Default project:

```text
work/xiaoetong-video-downloader
```

Expected files:

```text
work/xiaoetong-video-downloader/config.json
work/xiaoetong-video-downloader/scripts/download_alive_replay.py
```

## Config Fields

`config.json` should contain:

```json
{
  "host": "appxxxx.h5.xet.pomoho.com",
  "cookie": "private user cookie",
  "app_id": "appxxxx",
  "product_id": "l_xxxxx",
  "download_dir": "download"
}
```

Never print `cookie`.

## Cookie Refresh

If the API says login expired:

1. Ask the user to open the authorized replay in the browser while logged in.
2. Ask the user to copy the `Cookie:` request header locally.
3. Read it with `pbpaste`.
4. Update only the `cookie` field in `config.json`.
5. Do not paste it into chat or final output.

## URL Handling

Prefer full resolved URLs like:

```text
https://appxxxx.h5.xet.pomoho.com/v4/course/alive/l_xxxxx?app_id=appxxxx&type=2
```

Short links may need browser resolution before the script can parse `host`, `app_id`, and `product_id`.
