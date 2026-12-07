# Media Toolkit

windows TUI app for downloading video and audio content from multiple web pages in different containers, audio or video quality locally.

## Features

- download audio and video content from web pages (that are supported in yt_dlp library)
- donwloading and convertion runs locally
- downloading task can be paused, resumed, stopped or restarted
- if video is selected, audio kbps and height settings are taken in cocederation at the same time!
- 3 downloads can run at the same time, rest will be pending in queue
- if playlist is selected, mulitple videos from url will be downloaded (typically playlist or mix in YouTube) with UI element, that shows playlist content and state of every item

Every downloading task have states, which are represented by emoji before the title.

1. 🟡 - Task is registered, but not ready and needs to be setupped
2. ▶  - Task is ready and is waiting to be started
3. ⌛ - Task is currently in process
4. ✔  - Task successfuly finished
5. ⏸️ - Task is paused
6. ⏹️ - Task is cancelled
7. ❌ - Task failed

## How to use

1. copy url adress into input
2. select requested container
3. select requested audio quality in kbps (if not selected, best quality will be choosen)
4. select requested video quality in height (if not selected, best quality will be choosen)
6. press convert or space button

- downloaded content will appear in download folder (folder will be called convertor_{task_id})
- app also supports keybindings, that are shown in footer of the app
- if audio is downloaded, height setting is ignored

---

## Installation

UV is required to compile the app. Rest is automated.

Firstly we need to download dependencies with command in root folder

- uv run scripts/setup.py

This command will download python dependencies and also vendor folder with ffmpeg and Deno JS runtime.
Than we have to run

- uv run python -m nuitka src/media_toolkit

to compile app with Nuitka python compiler into executable. Compilation will take some time mainly due to compiling yt_dlp library. After compilation, exe file will be located in build folder.

In case to run app with interpreter, you can used also in root folder

- uv run media-toolkit

---

## Architecture

Application consists of multiple components separated in frontend and backend

![Architecture Diagram](docs/main_architecture.drawio.svg)

### Service

lowest level of abstraction, where is implemented execution logic of specific problem. Typicaly contains logic with yt_dlp library (downloading, stopping, fetching metadata, ect.)

### Task

abstraction over specified service. Is's response is more unified interface (not necessary between other services) and creating life-cycle of current service

### TaskManager

separates task scheduling from it's execution. Each task is executed on separated thread to avoid blocking IO bound tasks. Also serves as API entry point to backend. Application does not need any network comunication between components so every other abstraction serves no purpose.

### EventBus

secures event-driven comunication between different components with predefined Events. EventBus subscribe and publish actions to these Events to avoid direct dependencies.

### TUI

application use terminal to render UI components (mainly for estetics) written in Textual framework. TUI design is more monolitic, because framework naturaly creates structure in OOP paradigm that surves its purpose. Different parts of TUI comunicates between each other with Textual messages and between backend components with EventBus.

---

## Limitations

- repository does not contain any tests. This is only side project and I want to focus on the other ones
- ffmpeg conversion can sometimes takes longer especially in higher height settings
- downloading from sites, that have content behind login gate can be rejected. This could be fixed by using cookies from browsers, however in case of portfolio project on interview, it feels less appropriate for me. It would also be unreliable (everyone use different brower, browsers encryption).

- backend architecture is bit more complex than is has to be, however it was designed in case of adding additional features like converting local files