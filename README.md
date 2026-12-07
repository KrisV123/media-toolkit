# Media Toolkit

Media Toolkit is a Windows terminal-based application for downloading and converting audio and video from websites supported by yt-dlp. It provides format and quality selection and management of multiple concurrent downloads.

## Features

- download audio and video content from web pages (that are supported in yt_dlp library)
- downloading and convertion runs locally
- downloading task can be paused, resumed, stopped or restarted
- if video is selected, audio kbps and height settings are taken into concederation at the same time!
(audio kbps applyes only on formats, which can set it directly)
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

- in case, that quality settings could not be satisfied (video with specific quality does not exist), quality of downloaded video will be showen

## How to use

1. Copy url adress into input
2. Select requested output format
3. Select requested audio quality in kbps (if not selected, best quality will be choosen)
4. Select requested video quality in height (if not selected, best quality will be choosen)
5. Press the convert button or use the Space key

- downloaded content will appear in download folder (folder will be called convertor_{task_id})
- app also supports keybindings, that are shown in footer of the app
- if audio format is downloaded, video quality setting is ignored

---

## Installation

UV and python 3.14 is required to compile the app. Rest is automated.

Firstly we need to download dependencies with command in root folder

- uv run py -m scripts/setup.py

This command will download python dependencies and also vendor folder with ffmpeg and Deno JS runtime.
Than we have to run

- uv run py -m nuitka src/media_toolkit

to compile app with Nuitka python compiler into executable. Compilation will take some time mainly due to compiling yt_dlp library. After compilation, exe file will be located in build folder.

In case to run app with interpreter, you can used also in root folder

- uv run media-toolkit

---

## Architecture

Application consists of multiple components separated in frontend and backend

- *Frontend*: TUI, TUI elements interfaces
- *Backend*: Service, Task, TaskManager, EventBus

![Architecture Diagram](docs/main_architecture.drawio.svg)

### Service

A low-level abstraction responsible for implementing and executing specific functionality. It encapsulates the underlying implementation details, such as libraries, external tools, or custom logic.

A Service can be implemented using any programming paradigm, structure, or combination of components, without imposing a particular implementation approach.

### Task

A higher-level abstraction built on top of a Service. It provides a more consistent interface for interacting with different services and manages their lifecycle, while allowing implementations to expose additional functionality or adapt to specific requirements.

### TaskManager

Separates task scheduling from execution. It manages task registration, metadata retrieval, execution queues, and worker concurrency. Blocking task operations are executed in background threads to avoid blocking the asynchronous event loop. Also serves as API entry point to backend. Application does not need any network comunication between components so every other specified API component serves no purpose.

### EventBus

Provides event-driven communication between components through a publish-subscribe mechanism. It allows components to react to predefined events without requiring direct references to their subscribers.

### TUI

Provides the terminal-based user interface for more convinient interaction and presentation of task information. It is built using the Textual framework. UI components communicate through Textual messages, while interaction with the backend is handled through TaskManager and events defined in EventBus.

---

## Limitations

- repository does not contain any tests. This is only side project and I want to focus on the other ones
- ffmpeg conversion can sometimes takes longer especially in higher height settings
- downloading from sites, that have content behind login gate can be rejected. This could be fixed by using cookies from browsers, however in case of portfolio project on interview, it feels less appropriate for me. It would also be unreliable (everyone use different brower, browsers encryption).

- backend architecture is bit more complex than is has to be, however it was designed in case of adding additional features like converting local files