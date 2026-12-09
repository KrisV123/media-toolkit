# Backend Architecture

## TaskManager

TaskManager responsibility is to concurently execute tasks without waiting on IO bound operations and represent single entry point to register requested task

### Decisions

#### Singleton Pattern

TaskManager is represented as singleton object to avoid bugs with multiple instances. TaskManager instance could be also saved into variable in frontend, however TaskManager also serves as entry point to the backend and singleton is personally imported object serves better. It's more declatative and is not hidden in MRO structure of the application.

#### General Parallelism

For parallelism is chosen asynchronous concurreny to threat task management simultaniously with asyncio library and task download process is redirected to different thread. As concurency model is chosen worker model.

Asynchronous concurrency is the best fit in this case. In real-life scenario, only single-digit to low double-digit of downloads are executed simultaniously, so any true paralelism is not necessary. The main problem are IO bound operations. These operations could be handled with threads, however asyncio solves almost every problem and only downloading process is redirected to them (In yt_dlp library, which is used to download content, threads are released during download in CPython)

#### Asynchronous library

Asyncio library is chosen mainly because it do its job and is included in standart library. Concurency model does not need any special behaviour so worker model was naturally the best fit in this problem and was the simplest way to implement.

#### Data Structures

For main data structure to track order of the tasks is used Stable Priority Queue. FIFO was required for natural workflow of the tasks, however, when task was paused, there were two situatons, that could occure.

1. Task holded the worker and the other one could not took its place
2. Worker was released, however paused task went to the back of the queue and was finished last (naturally I would like to finish not-ended task firstly)

Stable Priority Queue solves each of them. Worker could be released and after returning back to the queue gets higher priority to skip the queue. Stable Priority Queue is implemented as wrapper around asyncio.PriorityQueue. There is also standart queue for for metadata routines. Medatada routines are short and can not be stopped, so queue is sufficient. More about them later.

#### API

TaskManager also serves as an entry point into the backend. Application does not need to use any Web Service API and any other abstraction will by only wrapper around specific methods over other classes.

### How it works

#### Initialization

To run TaskManager, firstly we have to initialized the object and then run method start(). This method spawns preset number of workers. Manager contains two worker types, basic worker and metadata worker. Basic worker is mainly for raw downloading and metadata worker is only for fetching metadata.

When are used only basic workers and TaskManager use all of them, frontend after registering another one can display only empty UI element, because metadata could be resolved only right before downloading operation.

#### Registering task and workflow

When we want to register the task, whe can use method register(), which takes type of the task and DownloadInfo object generated from TUI. Method creates RegistryItem object, that holds task, info if it's pending and if task is running or not. RegistryItem is inserted to _task_registry to track information of every task, that is or was running. Currently, finished tasks are not deleted from the registry, because it is the only way, how to track them. It does not have any downsites and in real-life scenario and ammount of memory taken by registry is not significant.

Tasks are firstly taken into the metadata queue. Each task will be taken by metadata worker and executed. Task should be designed in way to recive metadata into internal state. TaskManager only provides way of parallel execution. After finishing, queue will be pushed into the stable priority queue, where each task will be taken by basic worker. Worker executes _run_new_task() method, that decides based on task state, what should happend. If task is executed and paused during process, it will be removed from worker and returned to the queue with higher priority.

More detailed workflow is shown in the graph:

![TaskManager Diagram](/docs/task_manager.drawio.svg)