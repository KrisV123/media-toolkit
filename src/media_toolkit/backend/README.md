# Backend Architecture

## EventBus

EventBus is a component that provides communication between different components. It uses the publish-subscribe pattern, closely related to the Observer pattern, to implement event-driven communication.

EventBus is meant to be used by defining its onw instance in a specific component. This helps with encapsulating the logic and prevents ocasional race conditions.

### Events

The `Event` class represents an event and uses a generic `ParamSpec` to define the expected signature of its callbacks.

The `Events` class contains predefined event objects used throughout the application.

The generic type information allows static type checkers to verify whether registered callbacks and arguments passed to `publish()` are compatible with the event's expected signature. This is a static check; no runtime validation of callback signatures is performed.

### API

EventBus provides only a few methods to keep the implementation simple and avoid unnecessary functionality that would increase maintenance costs:

1. **`subscribe()`**
   - Registers a callback for an event.
   - The callback must have a compatible signature with the event.

2. **`subscribe_once()`**
   - Registers a callback that is automatically removed before its invocation.
   - The callback is therefore invoked at most once for that registration.

3. **`unsubscribe()`**
   - Removes a callback registered for an event, regardless of whether it was registered permanently or through `subscribe_once()`.
   - Does nothing if the callback is not registered.

4. **`publish()`**
   - Invokes all callbacks registered for the given event, passing the provided arguments.
   - Callbacks registered through `subscribe_once()` are removed before invocation.
   - Callbacks are executed synchronously in the thread that calls `publish()`.

### Thread Safety

All methods are implemented with thread safety in mind.

A `threading.Lock` protects internal subscriber collections and their modifications. The lock is released before callbacks are executed, allowing callbacks to interact with EventBus without holding its internal lock.

However, this does not guarantee thread safety of the callbacks themselves. Multiple threads can publish the same event simultaneously, which means the same callback may also be executed concurrently. Callbacks that access shared mutable state must handle their own synchronization.

---

## TaskManager

TaskManager's responsibility is to execute tasks concurrently without blocking on I/O-bound operations and to provide a single entry point for registering requested tasks.

### Decisions

#### Singleton Pattern

TaskManager is implemented as a singleton class to avoid bugs caused by multiple instances.

The TaskManager instance could also be stored in a frontend variable. However, since TaskManager also serves as the entry point to the backend, importing the singleton object directly is a better fit.

This approach is more declarative and does not hide the instance within the application's MRO structure.

#### General Parallelism

Asynchronous concurrency was chosen to handle task management simultaneously using the `asyncio` library, while the task download process is delegated to a separate thread. The worker model was chosen as the concurrency model.

Asynchronous concurrency is the best fit for this use case. Only a few user requests are executed simultaneously, so true parallelism is not necessary.

The main challenge is handling I/O-bound operations. These operations could be handled using threads. However, `asyncio` addresses almost all concurrency requirements, and only operations involving network requests are delegated to threads.

#### Asynchronous Library

The `asyncio` library was chosen mainly because it does its job and is included in the standard library.

The concurrency model does not require any special behavior, so the worker model was naturally the best fit and the simplest approach to implement.

#### Data Structures

The main data structure used to track task execution order is a **Stable Priority Queue**. FIFO ordering was required to provide a natural workflow.

However, pausing a task introduced two potential problems:

1. **Worker occupation:** The task kept occupying a worker, preventing another queued task from being executed.
2. **Queue ordering:** The worker was released, but the paused task was placed at the back of the queue and would therefore be executed last.

**Scheduling approach**

The scheduling approach addresses both issues:

- Pausing a task releases its worker, allowing other tasks to proceed.
- When resumed, the task is reinserted into the queue with a higher priority, allowing it to overtake regular pending tasks.
- FIFO ordering is still preserved among tasks with the same priority.

**Queue implementation**

The Stable Priority Queue is implemented as a wrapper around `asyncio.PriorityQueue`.

A standard FIFO queue is also used for metadata operations. Metadata operations are generally shorter than downloads and do not support pausing or priority changes, so a regular queue is sufficient.

#### API

TaskManager also serves as an **in-process API** to the backend.

The application does not need to use a Web Service API, and any other abstraction would only be a wrapper around specific methods of other classes.

### How It Works

#### Initialization

To run TaskManager, we first have to initialize the object and then call the `start()` method.

This method spawns a preset number of workers (three of each type). The manager contains two types of workers:

- **Basic workers:** Primarily responsible for downloading raw data.
- **Metadata workers:** Only responsible for fetching metadata.

**Hypothetical scenario**

If TaskManager had only basic workers and all of them were occupied, the frontend might display only an empty UI element after another task was registered, because metadata would only be resolved immediately before the download operation.

#### Registering a Task and Workflow

To register a task, we can use the `register()` method, which takes the task type and a `DownloadInfo` object generated by the TUI.

**Task registration**

The method creates a `RegistryItem` object that stores:

- The task.
- Whether it is pending.
- Whether it is running (for synchronization purposes).

The `RegistryItem` is inserted into `_task_registry` to track information about every task that is or has been running.

Currently, task references are not deleted during the application's lifecycle. In typical use, the application will track only a few tasks, so the memory used by the registry is insignificant.

The application can also easily interact with already completed tasks if needed.

**Task execution workflow**

Tasks are initially placed in the metadata queue. The execution process then follows these steps:

1. **Metadata retrieval:** Each task is picked up and executed by a metadata worker. The task should be designed to receive metadata into its internal state. TaskManager only provides a way to execute tasks in parallel.

2. **Scheduling:** After the metadata operation finishes, the task is pushed into the Stable Priority Queue.

3. **Execution:** A basic worker picks up the task and executes the `_run_task()` method, which decides what should happen based on the task's state.

4. **Pause and resume:** If a task is running and gets paused during execution, it is removed from the worker and returned to the queue with a higher priority after the `resume_task()` method is called.

A more detailed workflow is shown in the diagram:

![TaskManager Diagram](/docs/task_manager.drawio.svg)

#### Stopping TaskManager

At the end of the application's lifecycle, the `shutdown()` method is called to shut down TaskManager in a controlled manner.

It performs the following steps in order:

1. Stops and cancels all non-terminal tasks.
2. Empties the metadata queue.
3. Empties the priority queue.
4. Requests cancellation of metadata workers.
5. Requests cancellation of basic workers.
6. Waits for all worker coroutines to finish.
7. Clears both worker lists.

**Task cleanup**

Tasks are stopped first to ensure that their execution is properly interrupted and that task-specific cleanup can take place before shutting down the workers.

**Queue cleanup**

The queues are then emptied to prevent workers from picking up pending tasks during shutdown.

The metadata queue is cleared first because metadata workers move tasks from this queue into the priority queue. Clearing the priority queue afterwards ensures that tasks already transferred from the metadata queue are also discarded.

**Worker termination**

Once both queues are empty, cancellation is requested for both worker groups. The application then waits for all worker coroutines to terminate before clearing their references.

**Worker tracking**

Clearing the worker lists resets TaskManager's worker tracking, allowing a new set of workers to be created if the application is restarted.

---

## Service and Task

The backend separates the implementation of an operation from its lifecycle management and interaction with the rest of the application.

A **Service** is a low-level component responsible for implementing the actual functionality of an operation. There is no universal Service base class or interface.

A **Task** is a higher-level abstraction built around a Service. It provides a common interface, so that TaskManager can schedule different operations in the same way, and it manages the state of the operation.

### Task Interface

The abstract `Task` class defines the interface that every task implementation must provide. Each task is initialized with a `DownloadInfo` object and a unique ID, and provides its own `EventBus` instance for communicating task-related events.

The main role of the interface is to satisfy the requirements of TaskManager. The frontend can require additional methods, which are defined by protocols, so it does not depend on concrete task classes.

TaskManager calls the main methods in this order:

1. **`get_metadata()`**
   - Retrieves and stores metadata required by the task.
   - Runs in a separate thread, so it can perform I/O-bound operations.

2. **`setup()`**
   - Performs initialization or validation and returns `True` if the task is ready to proceed.
   - Runs on the event loop, so it must not perform blocking operations.

3. **`start()`**
   - Executes the actual operation in a separate thread.

The remaining methods control an already registered task:

- **`stop()`** requests an interruption and is used to pause the task.
- **`prepare_resume()`** resets interruption flags and prepares a paused task for the next execution.
- **`cancel()`** removes files created by the task and resets or releases its resources.

Note that `Task.stop()` only pauses the task, while `TaskManager.stop_task()` pauses and then cancels it.

### Task Contract

The `TaskState` enum defines the common states: `NOT_READY`, `READY`, `IN_PROCESS`, `FINISHED`, `FAIL`, `PAUSED` and `CANCELLED`.

The states and methods describe intended behaviour, not a strict state machine. This leaves room for operations that work very differently. However, TaskManager relies on the following rules:

- A new task starts as `NOT_READY` or `READY`.
- If `setup()` returns `False`, the task sets its state to `FAIL`.
- `start()` blocks until the operation ends or is interrupted, and reports errors through the task state instead of raising them.
- `stop()` sets the state to `PAUSED` and makes a running `start()` return.
- After `prepare_resume()`, the state is `NOT_READY` or `READY`.
- `cancel()` ends in the `CANCELLED` state.

The current reference implementation is `YtDlpBaseTask`.

### Progress Reporting

Progress reporting is not part of the `Task` class itself. A task exposes it through the `TaskSupportBasics` protocol, or `TaskSupportsCollection` if one URL can contain multiple videos.

It combines two approaches:

- **Push:** the Service receives updates from `yt-dlp` hooks and notifies the Task through an `EventBus`. The Task stores them as an immutable snapshot.
- **Pull:** the frontend reads the progress periodically, at its own pace.

Updates from the hooks do not arrive at a fixed rate. To keep the progress bar smooth, `ProgressState.estim_progress()` extrapolates the current value from the last known value, the download speed and the elapsed time.

## Interrupting FFmpeg (yt-dlp patch)

**Problem:** `yt-dlp` runs FFmpeg as a subprocess and does not expose a handle to it, so a running conversion cannot be interrupted through its hooks.

**Solution:** at runtime, the application wraps `Popen.__init__` from `yt_dlp.utils` (monkey patching). A `ContextVar` identifies which download created the process, so each Service can kill only its own processes. A process created after a stop request is killed immediately.

**Trade-off:** the patch depends on `yt-dlp` internals and may break after an update, therefore the version is pinned. It allows interrupting a conversion, but not resuming it: the task currently ends as `FAIL`.
