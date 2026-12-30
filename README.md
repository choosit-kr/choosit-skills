# 츄즈잇 스킬

[@_choosit](https://www.instagram.com/_choosit)이 직접 만들어 쓰는 클로드 코드 스킬 모음입니다.

| 스킬 | 하는 일 |
|---|---|
| [짤](skills/짤) | 방송 클립에서 원하는 장면을 대사로 찾아 소리 있는 영상(mp4)과 움짤(GIF)을 한 쌍으로 만듭니다 |

## 설치
```bash
git clone https://github.com/choosit-kr/choosit-skills
mkdir -p ~/.claude/skills
cp -R choosit-skills/skills/짤 ~/.claude/skills/
```
짤 스킬은 Python 3.8 이상, `yt-dlp`, `ffmpeg`가 필요합니다. 맥은 `brew install yt-dlp ffmpeg`로 설치합니다.

## 쓰는 법
클로드 코드에 이렇게 말하면 됩니다.
- "신인감독 김연경 분노 짤 다 모아줘"
- "이 장면, 던지는 순간부터 다시 잘라줘"

처음 쓸 때 저장 폴더를 물어봅니다.

## 저작권
이 저장소에는 도구만 있고 방송 영상이나 짤은 없습니다. 방송 화면의 권리는 방송사와 출연자에게 있으니 만든 짤은 개인 채팅에서만 쓰세요.
