# Backend Architecture

## TaskManager

TaskManager responsibility is to concurently execute tasks without waiting on IO bound operations and represent single entry point to register requested task

### Decisions

#### Singleton Pattern

TaskManager is represented as singleton class to avoid bugs with multiple instances. TaskManager instance could be also saved into variable in frontend, however TaskManager also serves as entry point to the backend and singleton is personally imported object serves better. It's more declatative and is not hidden in MRO structure of the application.

#### General Parallelism

For parallelism is chosen asynchronous concurreny to threat task management simultaniously with asyncio library and task download process is redirected to different thread. As concurency model is chosen worker model.

Asynchronous concurrency is the best fit in this case. In few requests from user are executed simultaniously, so any true paralelism is not necessary. The main problem are IO bound operations. These operations could be handled with threads, however asyncio solves almost every problem and only operations with network requests are redirected to them

#### Asynchronous library

Asyncio library is chosen mainly because it do its job and is included in standart library. Concurency model does not need any special behaviour so worker model was naturally the best fit in this problem and was the simplest way to implement.

#### Data Structures

The main data structure used to track task execution order is a Stable Priority Queue. FIFO ordering was required for a natural workflow. However, when a task was paused, two situations could occur:

1. The task kept occupying a worker, preventing another queued task from being executed.
2. The worker was released, but the paused task was placed at the back of the queue and would therefore be executed last.

The scheduling approach addresses both issues. Pausing a task releases its worker, allowing other tasks to proceed. When resumed, the task is reinserted into the queue with a higher priority, allowing it to overtake regular pending tasks. FIFO ordering is still preserved among tasks with the same priority.

Stable Priority Queue is implemented as a wrapper around asyncio.PriorityQueue. There is also a standard FIFO queue for metadata operations. Metadata operations are generally shorter than downloads and do not support pausing or priority changes, so a regular queue is sufficient.

#### API

TaskManager also serves as an in-process API into the backend. Application does not need to use any Web Service API and any other abstraction will by only wrapper around specific methods over other classes.

### How it works

#### Initialization

To run TaskManager, firstly we have to initialized the object and then run method start(). This method spawns preset number of workers (3 for each). Manager contains two worker types, basic worker and metadata worker. Basic worker is mainly for raw downloading and metadata worker is only for fetching metadata.

When are used only basic workers and TaskManager use all of them, frontend after registering another one can display only empty UI element, because metadata could be resolved only right before downloading operation.

#### Registering task and workflow

When we want to register the task, whe can use method register(), which takes type of the task and DownloadInfo object generated from TUI. Method creates RegistryItem object, that holds task, info if it's pending and if task is running or not (for synchronization purposes). RegistryItem is inserted to _task_registry to track information of every task, that is or was running.

Currently, tasks references are not deleted during aplications life cycle. In common use, app will track only few tasks and in that case, ammount of memory taken by registry is not significant. Also, app can easily interact with already finished tasks, if it's needed.

Tasks are firstly taken into the metadata queue. Each task will be taken by metadata worker and executed. Task should be designed in way to recive metadata into internal state. TaskManager only provides way of parallel execution. After finishing, queue will be pushed into the stable priority queue, where each task will be taken by basic worker. Worker executes _run_task() method, that decides based on task state, what should happend. If task is executed and paused during process, it will be removed from worker and returned to the queue with higher priority after calling resume_task() method.

More detailed workflow is shown in the graph:

![TaskManager Diagram](/docs/task_manager.drawio.svg)

#### Stopping TaskManager

At the end of the aplication's life-cycle is called shutdown() method, as a graceful way to turn of the TaskManager. Shutdown method will do these steps in particular order:

1. stops each running task
2. empty metadata queue
3. empty priority queue
4. send messege to turn of metadata workers
5. send messege to turn of turns of basic workers
6. waits until each worker properly finish
7. cleans worker slots

Tasks are stopped first, because not doing that can mess up almost every other step. Then are cleared queues to prevent jumping pending tasks into stopping workers. Also metadata queues are cleared firstly to prevent jumping tasks with finished metadata routines while clearing metadata queue in reversed order. Then we are asking to stop workers and waiting to process the request. And lastly we clear the workers slots. Starting the TaskManager spawns new workers, so in case of restarting, without clearing them could appear double the ammount of workers.
