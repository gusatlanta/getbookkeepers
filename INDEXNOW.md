# IndexNow for getbookkeepers.com

An IndexNow key file is at the site root:

- Key: `19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe`
- File: `https://www.getbookkeepers.com/19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe.txt`
- The file contains only the key (UTF-8, no HTML).

Do not ping until approved. After the key file is live, you can notify Bing, Yandex, and other IndexNow partners (Yahoo Search uses Bing's index, so a Bing ping covers Yahoo).

Ping one URL (GET):

```
https://www.bing.com/indexnow?url=https://www.getbookkeepers.com/&key=19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe
https://yandex.com/indexnow?url=https://www.getbookkeepers.com/&key=19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe
https://api.indexnow.org/indexnow?url=https://www.getbookkeepers.com/&key=19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe
```

Or POST JSON to https://api.indexnow.org/indexnow with host www.getbookkeepers.com, this key, keyLocation https://www.getbookkeepers.com/19W5LEbeIp8jskQtJoIpeGXbvYzgQGLe.txt, and a urlList.
