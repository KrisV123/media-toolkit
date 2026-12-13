# Frontend Architecture

The frontend is a terminal user interface (TUI) built with the `Textual` framework. It collects user input, displays the state of tasks and forwards user actions to the backend. It contains no downloading or conversion logic.

## Structure

```
MediaToolkitApp
├── Header
├── MainFrame
│   ├── DownloadsScrollable
│   │   └── DownloadSingleWidget / DownloadPlaylistWidget
│   │       ├── DownloadLabels
│   │       ├── Progress (progress bar + control buttons)
│   │       └── PlaylistCatalog (playlist only)
│   └── InputBar (URL, format, quality, playlist switch)
└── Footer (key bindings)
```

`DownloadSingleWidget` and `DownloadPlaylistWidget` share a common base class, `DownloadItem`. Styles are separated from the logic into CSS files.

## Communication with the Backend

The backend runs in the same process, so the frontend uses it directly:

- **Commands:** widgets call `TaskManager` to register, pause, resume and stop tasks.
- **Data:** registration returns a task object. Widgets read its state through the `TaskSupportBasics` and `TaskSupportsCollection` protocols, so they do not depend on concrete task classes.
- **Events:** widgets subscribe to the task's `EventBus` to react to changes of metadata and status.
- **Polling:** progress is read every 0.1 s.

## Events and Messages

The frontend distinguishes two mechanisms:

- **`EventBus`** delivers notifications from the backend.
- **`Textual` messages** deliver notifications inside the UI, for example `ConvertRequested`, `RestartRequested` or `TaskStatusChanged`. They travel from a child widget to its parents.

An `EventBus` callback runs in the thread that published the event, which can be a worker thread. The callbacks therefore do not change the UI directly. They only post a `Textual` message, which is thread-safe, and the UI is updated by the message handler.

## Playlist Widget

A playlist can contain a large number of videos. Building every row from separate widgets made the TUI lag, so `PlaylistCatalog` is a custom widget based on the `Textual` Line API:

- It is a single widget that stores one small data object per video.
- It draws the rows itself in `render_line()`.
- When the progress changes, it repaints only the affected row.

## Input and Controls

The frontend checks only the form of the input, such as a missing URL or format. Checks related to the operation itself belong to the backend.

The application can be controlled entirely by keyboard. The available key bindings are shown in the footer.