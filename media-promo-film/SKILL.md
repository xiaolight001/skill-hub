---
name: media-promo-film
description: `宣传视频` 用时间轴、浏览器预览和无头逐帧导出制作 1920×1080 宣传视频。
---

# 宣传视频

画面由播放时间决定。预览和导出调用同一个绘制函数。分镜只写各镜时长，绝对起止由程序排出来。新片从 `vendor/skills-hub/media-promo-film/template/` 整份复制（路径相对仓库根）。

## 新开一片

把 `vendor/skills-hub/media-promo-film/template/` 整份复制到目标项目里，目录名自定。复制后的根下有 `app/`、`assets/`、`audio/`。

在 `app/` 执行 `npm install`。需要本机已安装 Chrome，以及能在命令行找到的 `ffmpeg`（或设置环境变量 `FFMPEG` 指向 `ffmpeg.exe`）。

然后改三处，示例内容都换成这一片自己的：

1. `src/reel.ts` 的分镜表：镜名、时长、转场、屏幕字、旁白。
2. `src/shots/` 里的镜头。`film.ts` 在绘制前调用它们。
3. 模型、贴图、字体放 `assets/`，由 Vite 挂到 `/assets`。

## 时间

- 1920×1080，60 帧/秒。
- 每镜只写 `duration`。`transition` 加在该镜结束之后，不占前后两镜的时长。转场期间仍算上一镜。
- 旁白 `at`、屏幕字 `at`、音效 `at` 都相对本镜开头。有旁白时第一句的 `at` 必须是 0。一句字幕只占一行，放不下就拆成下一句。
- 屏幕字在左上，中文旁白在底部，英文在中文下面。中文用 Noto Sans SC，英文用 IBM Plex Mono，白字黑描边。
- 某一镜可以没有旁白、没有屏幕字。

## 镜头

一个镜头函数接收时刻，归自己时改场景，不归自己时什么都不做。后写的调用后执行。没有镜头接管的时间，画面停在场景的默认状态。

小窗先画进离屏目标，再贴回主画面。`captureFeed` 默认导出整幅画面；有单独一路画面时，改成导出那一路。

## 预览

在 `app/` 执行 `npm run dev`，打开 http://127.0.0.1:5173 。端口固定，已经有一个在听就不要再起一个。

- `?t=12` 从成片第 12 秒开始。`?shot=02镜` 从该镜开头开始。
- 空格播放或暂停。`←` `→` 跳 1 秒，按住 Shift 跳 5 秒。`,` `.` 进退一帧。`[` `]` 上一镜、下一镜。`L` 循环当前镜。`H` 隐藏读数和按钮。
- 分镜按钮由分镜表生成，点一下跳到该镜开头。
- 地址加 `?export=1` 时藏起控件。导出脚本自己会加，平时不用打开。

读数是 `镜名  分:秒:帧 / 全片时长`，帧按 60 帧/秒计。

## 导出

都在 `app/` 下执行。导出另开预览端口 5190，并关掉热更新，不占用 5173。无头 Chrome 按时间逐帧截 `#frame`，送进 ffmpeg。视频是 H.264。没有旁白和配乐文件时成片不带声轨。

草稿，每帧 1 次采样，输出 `out/draft.mp4`：

```bash
npm run draft
```

只导出一段。`--from` 和 `--to` 是成片绝对秒，不是镜号。要含某一镜，`--to` 用该镜的 `end`；该镜后面的转场在下一镜 `start` 之前，需要转场就把 `--to` 设到下一镜的 `start`。模板里 01镜 到 4 秒，转场接到 5.2 秒：

```bash
npx tsx scripts/render.ts video --samples 1 --from 0 --to 5.2 --out ../out/clip.mp4
```

正式导出，每帧在快门（帧时间的 0.2）内取 8 次再平均：

```bash
npx tsx scripts/render.ts video --samples 8 --out ../out/final.mp4
```

静帧。不写 `--t` 时，每个镜的开头各一张，写到 `out/stills/`：

```bash
npm run stills
npx tsx scripts/render.ts stills --t 0,4.0 --out ../out/stills
```

只要某一路小窗、不要整幅成片时：

```bash
npx tsx scripts/render.ts video --feed ../out/feed --t 0,4
```

成片放在 `out/`，不提交。

## 声音

默认无声。`audio/vo.wav` 与 `audio/music.wav` 两份都放好以后，只有导出会混进去，旁白音量 1，配乐 0.35。预览不播放。

音效是可选项。短 wav 放在 `audio/sfx/`，文件名只含小写字母、数字和连字符。在分镜的 `cues` 里写相对本镜的 `at`。要铺满一段就写 `until`，素材循环到那一秒。没有这些文件、也没有 `cues` 时，导出不带声轨。
