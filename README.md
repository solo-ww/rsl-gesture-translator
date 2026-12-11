# Тренажёр дактильной азбуки русского жестового языка

Курсовую работу по дисциплине **«Нейронные сети»** выполнили **Терещенко Сергей, Пушкарь Денис, Егоров Максим**.

## Как работает тренажёр

Пользователь выбирает букву, смотрит видеоэталон и записывает одну короткую попытку с веб-камеры. Тренажёр передаёт клип модели и сообщает, какую букву она распознала. При слабом прогнозе интерфейс предлагает повторить жест.

В [тренажёре](camera_demo.html) доступны все 33 буквы и [отдельный видеоэталон](examples/letters) со звуком для каждой. Интерфейс и распознавание обслуживает один Python-сервер. В локальной версии запись обрабатывается на компьютере, в размещённой версии — на сервере. Клип удаляется после обработки.

## Подготовка и запуск

Для запуска нужны Python 3.9–3.11, браузер и веб-камера. Склонируйте ветку тренажёра и откройте папку проекта.

```bash
git clone --branch feat/trainer-ui https://github.com/solo-ww/rsl-gesture-translator.git
```

```bash
cd rsl-gesture-translator
```

### macOS и Linux

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements-recognition.txt
```

```bash
mkdir -p models
```

```bash
curl -fL 'https://rndml-team-cv.obs.ru-moscow-1.hc.sbercloud.ru/datasets/bukva/models/MobileNetV2_TSM.onnx' -o models/MobileNetV2_TSM.onnx
```

```bash
.venv/bin/python camera_demo.py
```

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-recognition.txt
```

```powershell
New-Item -ItemType Directory -Force models
```

```powershell
curl.exe -fL 'https://rndml-team-cv.obs.ru-moscow-1.hc.sbercloud.ru/datasets/bukva/models/MobileNetV2_TSM.onnx' -o models/MobileNetV2_TSM.onnx
```

```powershell
.\.venv\Scripts\python.exe camera_demo.py
```

### Проверка жеста

Откройте [локальную страницу](http://127.0.0.1:8765/). Выберите букву и посмотрите эталон. Нажмите «Включить камеру», разрешите доступ и нажмите «Записать и проверить». Покажите одну букву во время записи. Тренажёр покажет «Верно», назовёт другую распознанную букву или предложит повторить жест.

По умолчанию для зачёта выбранная буква должна стать первым вариантом модели с уверенностью от 40%. Нажмите «Лёгкий режим», чтобы зачесть также достаточно похожую букву из трёх первых вариантов. Нажмите кнопку снова для возврата к обычному зачёту.

### ИИ-зеркало

Включите камеру и нажмите «ИИ-зеркало». [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Web) определяет 21 точку кисти в браузере. Для всех 33 букв тренажёр сравнивает изгиб пальцев с эталоном и подсвечивает палец, который стоит согнуть или выпрямить.

Для **Д, Ё, З, Й, Ц, Щ, Ъ и Ь** ИИ-зеркало также рисует траекторию запястья и подсказывает движение по видеоэталону. Оценку всей буквы по записанной попытке даёт Bukva. Предпросмотр камеры и эталон отображаются зеркально. Кадры, которые получает Bukva, сохраняют исходную ориентацию камеры.

Render скачивает компоненты зеркала при сборке. Для местного запуска зеркала на macOS или Linux выполните из папки проекта:

```bash
bash setup-mirror.sh
```

## Развёртывание сайта по HTTPS

Создайте Python Web Service на Render из URL публичного репозитория и выберите ветку с тренажёром. Версия Python указана в `.python-version`. Сборка установит зависимости, загрузит официальные веса Bukva и проверит их контрольную сумму. [Развёртывание Web Service на Render](https://render.com/docs/web-services)

**Build Command**

```bash
bash build-render.sh
```

**Start Command**

```bash
gunicorn --bind "0.0.0.0:$PORT" --workers 1 --timeout 45 camera_demo:app
```

Укажите `/health` в поле Health Check Path. Render выдаёт публичный адрес с HTTPS. Откройте его в браузере и проверьте доступ к камере. [HTTPS на Render](https://render.com/docs/web-services#tls-certificates)

## Распознавание из файла

Передайте модулю короткое видео с одним жестом.

```bash
.venv/bin/python recognizer.py путь_к_попытке.mp4
```

## Интерфейс модуля

```python
from recognizer import predict

letter, confidence = predict(video_path)
```

`video_path` — путь к файлу с одной попыткой. Результат содержит метку одной из 33 букв или `no_event` и оценку уверенности от 0 до 1. Пустой, повреждённый или слишком короткий клип даёт `("no_event", 0.0)`.

## Проверка

На MacBook M2 проверены загрузка всех 33 видеоэталонов и три вида ответа интерфейса. На двух размеченных клипах модель правильно распознала «А» и динамическую «Й». Уверенность составила 0,94 и 0,43 соответственно. Порог для повторной попытки предварительный, его можно настроить после прогона на живых записях.

## Источник модели

Предобученные веса MobileNetV2-TSM, порядок классов и параметры обработки кадров взяты из [ai-forever/bukva](https://github.com/ai-forever/bukva). В курсовой реализован отдельный модуль, который обрабатывает законченный видеоклип и передаёт результат интерфейсу. [Статья Bukva](https://arxiv.org/abs/2410.08675) · [Условия использования](https://github.com/ai-forever/bukva#license)

Видеоэталоны нарезаны из ролика `жесты.mp4` по подписям букв в кадре.
