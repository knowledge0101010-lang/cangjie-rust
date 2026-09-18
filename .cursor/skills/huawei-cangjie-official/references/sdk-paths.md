# Official SDK paths

## Huawei download

- Site: https://cangjie-lang.cn/download/1.0.5
- Asset: `cangjie-sdk-mac-aarch64-1.0.5.tar.gz`
- Auth download pattern (site JS):  
  `https://cangjie-lang.cn/v1/files/auth/downLoad?nsId=142267&fileName=cangjie-sdk-mac-aarch64-1.0.5.tar.gz&objectKey=698acea5bd66ae22b62330ae`

## Local layout

```
/Users/gojunjang/Projects/CJPLUK/sdk/
  cangjie-official-1.0.5/cangjie/   # CANGJIE_HOME (1.0.5)
  cangjie-eh-beta/README.md         # experimental stub only
```

## macOS link

Always set `SDKROOT=$(xcrun --sdk macosx --show-sdk-path)` or builds fail with `-lSystem` / undefined symbols.
