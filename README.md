# Media Toolkit

Media Toolkit is a Windows *terminal-based application* for downloading and converting **audio and video** from websites supported by `yt-dlp`. It provides **format, quality selection** and management of *multiple concurrent downloads*.

![Application Preview](assets/app_preview.gif)

## Features

- Download **audio and video** content from web pages supported by the `yt-dlp` library
- All downloading and conversion operations run **locally**
- Downloading task can be *paused, resumed, stopped, or restarted*
- If a video is selected, **audio kbps and height settings** are taken into consideration at the same time!
(audio kbps applies only to formats, which can be set directly)
- **3 downloads** can run at the same time, the rest will be pending in the `queue`
- If *playlist* is selected, multiple videos from the URL will be downloaded (typically a playlist or mix in YouTube) with a UI element, that shows the **playlist content and state** of every item

Every downloading task has *states*, which are represented by emojis before the title.

1. 🟡 - Task is registered, but not ready and needs to be setupped
2. ▶  - Task is ready and is waiting to be started
3. ⌛ - Task is currently in process
4. ✔  - Task successfully finished
5. ⏸️ - Task is paused
6. ⏹️ - Task is cancelled
7. ❌ - Task failed

- in case that **quality settings** could not be satisfied (a video with specific quality does not exist), quality of the downloaded video will be shown.

## How to use

1. Copy the `URL address` into the input field
2. Select the desired **output format**
3. Select desired **audio quality (kbps)**. If no quality is selected, the best available quality will be used
4. Select requested **video quality (height)**. If no quality is selected, the best available quality will be used
5. Press the **convert button** or use the `Space` key

- Downloaded content will be saved in a folder named `media_toolkit_{task_id}` inside the *download directory*.
- The app also supports **keybindings**, that are displayed in the footer
- If audio format is selected, *video quality setting* is ignored

## Disclaimer

This is a *portfolio project* intended for **educational purposes**. Download only content you created, that is *openly licensed*, or that you have permission to download. You are responsible for complying with **copyright law** and the **terms of service** of the source website. This project is **not affiliated** with YouTube or any other platform.

## Installation

`UV` and `Python 3.14` are required to compile the application. Everithing else is automated.

First, download the **dependencies** by running the following command from the root directory:

- `uv run py -m scripts/setup.py`

This command downloads the Python dependencies and also the `vendor` folder with `FFmpeg` and `Deno` JS runtime.
Next, run:

- `uv run py -m nuitka src/media_toolkit`

This compiles the application into an **executable** using the `Nuitka` Python compiler. Compilation may take some time, mainly because of the `yt-dlp` library. Once compilation is complete, the executable will be located in the *build folder*.

Alternatively, you can run the application directly using the **Python interpreter** from the root directory:

- `uv run media-toolkit`

## Architecture

The application consists of multiple *components* divided into the **frontend** and **backend**:

- *Frontend*: `TUI` and TUI elements interfaces
- *Backend*: `Service`, `Task`, `TaskManager` and `EventBus`

### API

The backend API is *handle-based*: the frontend registers a task through `TaskManager` and receives a **direct reference** to it. The handle exposes the task's *state and data*, while `TaskManager` controls **scheduling** and the *task lifecycle*.

Frontend widgets depend on **protocols** rather than concrete task classes, so each one relies only on the *handle interface* it needs.

![Architecture Diagram](docs/main_architecture.drawio.svg)

### Service

A low-level *abstraction* responsible for implementing and executing specific functionality. It **encapsulates the underlying implementation details**, such as libraries, external tools, or custom logic.

A Service can be implemented using any programming paradigm, structure, or combination of components, without imposing a particular implementation approach.

### Task

A higher-level *abstraction* built on top of a `Service`. It provides a more consistent **interface** for interacting with different services and manages their *lifecycle*, while allowing implementations to expose additional functionality or adapt to specific requirements.

### TaskManager

Separates **task scheduling** from **execution**. It manages *task registration*, *metadata retrieval*, *execution queues*, and **worker concurrency**. Blocking task operations are executed in **background threads** to avoid blocking the *asynchronous event loop*. Also serves as the **API entry point** to the backend. The application does not need any network communication between components, so every other specified API component serves no purpose.

More about it in [Backend documentation](src/media_toolkit/backend/README.md).

### EventBus

Provides **event-driven communication** between components through a *publish-subscribe mechanism*. It allows components to react to predefined events without requiring **direct references** to their subscribers.

More about it in [Backend documentation](src/media_toolkit/backend/README.md).

### TUI

Provides the **terminal-based user interface** for more convenient interaction and presentation of task information. It is built using the `Textual` framework. UI components communicate through *Textual messages*, while interaction with the backend is handled through `TaskManager` and events defined in `EventBus`.

More about components can be found at [Backend documentation](src/media_toolkit/backend/README.md) and [Frontend documentation](src/media_toolkit/frontend/README.md)

---

## Limitations

- **Automated tests** have not been implemented yet
- `FFmpeg` conversion can sometimes take longer, especially in higher height settings
- Downloading from sites that have content behind a *login gate* can be rejected. This could be fixed by using cookies from browsers, however in the case of a portfolio project on interviews, this approach feels less appropriate. It would also be unreliable (everyone uses different browsers, browser encryption).

- **Backend architecture** is a bit more complex than it has to be, however it was designed in case of adding additional features like *converting local files*.