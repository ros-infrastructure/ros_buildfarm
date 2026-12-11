@(SNIPPET(
    'builder_system-groovy',
    command=
"""// GROOM QUEUE BY CULLING DUPLICATE DOWNSTREAM BINARY JOBS
import jenkins.model.Jenkins
import hudson.model.Queue
import hudson.model.AbstractProject
import hudson.model.Job
import java.util.concurrent.TimeUnit
import java.util.regex.Pattern

def jenkins = Jenkins.get()
def queue = jenkins.getQueue()

long MAX_DURATION_SECONDS = 60L
Pattern PRUNE_CANDIDATE_PATTERN = ~/_binary$/

long startNanos = System.nanoTime()
long deadlineNanos = startNanos + TimeUnit.SECONDS.toNanos(MAX_DURATION_SECONDS)

Closure isTimeExpired = {
    return System.nanoTime() >= deadlineNanos || Thread.currentThread().isInterrupted()
}

def snapshotItems = queue.getItems()
println "Total queue items before pruning: ${snapshotItems.size()}"

// Cache transitive downstream lookups (lock-free)
Map downstreamCache = [:]
Closure getDownstreams = { Object task ->
    if (downstreamCache.containsKey(task)) {
        return downstreamCache[task]
    }
    Set downstreams = [] as Set
    if (task instanceof AbstractProject) {
        downstreams.addAll(task.getTransitiveDownstreamProjects())
    } else if (task instanceof Job) {
        def depGraph = jenkins.getDependencyGraph()
        downstreams.addAll(depGraph.getTransitiveDownstream(task))
    }
    downstreamCache[task] = downstreams
    return downstreams
}

// Map queued tasks to their snapshot Queue.Item
Map queuedTasksMap = [:]
for (Queue.Item item : snapshotItems) {
    queuedTasksMap.put(item.task, item)
}

// 1. Collect candidate downstream items that have an upstream currently queued
Map candidateMap = [:]
for (Queue.Item item : snapshotItems) {
    if (isTimeExpired()) {
        println "Timebox reached during candidate discovery."
        break
    }

    def upstreamTask = item.task
    def downstreams = getDownstreams(upstreamTask)
    if (!downstreams) {
        continue
    }

    for (Object downstreamTask : downstreams) {
        if (downstreamTask == upstreamTask) {
            continue
        }

        def taskName = downstreamTask.getName()
        if (taskName == null || !(taskName =~ PRUNE_CANDIDATE_PATTERN)) {
            continue
        }

        def downstreamItem = queuedTasksMap.get(downstreamTask)
        if (downstreamItem != null && !candidateMap.containsKey(downstreamItem)) {
            candidateMap.put(downstreamItem, upstreamTask)
        }
    }
}

println "Found ${candidateMap.size()} prune candidates."

int cancelledCount = 0
int failedCount = 0
int skippedGoneCount = 0

long lockWaitStartNanos = System.nanoTime()

// 2. Acquire Queue lock once; Queue.withLock guarantees unlock() via try/finally
Queue.withLock {
    long lockAcquiredMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - lockWaitStartNanos)
    println "Acquired Queue lock in ${lockAcquiredMs}ms. Cancelling candidates..."

    for (def entry : candidateMap.entrySet()) {
        if (isTimeExpired()) {
            println "Reached timebox limit (${MAX_DURATION_SECONDS}s). Stopping early."
            break
        }

        Queue.Item snapshotDownstreamItem = (Queue.Item) entry.key
        def downstreamTask = snapshotDownstreamItem.task
        Object upstreamTask = entry.value

        // Verify upstream is still queued
        if (queue.getItem(upstreamTask) == null) {
            skippedGoneCount++
            continue
        }

        // Fetch live Queue.Item under lock to avoid stale WaitingItem/BlockedItem references
        Queue.Item liveDownstreamItem = queue.getItem(downstreamTask)
        if (liveDownstreamItem == null) {
            skippedGoneCount++
            continue
        }

        try {
            if (queue.cancel(liveDownstreamItem)) {
                cancelledCount++
            } else {
                failedCount++
                println "queue.cancel() returned false for '${downstreamTask.name}' (itemClass=${liveDownstreamItem.class.simpleName})"
            }
        } catch (Exception e) {
            failedCount++
            println "Exception cancelling '${downstreamTask.name}': ${e.class.simpleName} - ${e.message}"
        }
    }
}

long elapsedMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos)
println "Pruning complete in ${elapsedMs}ms. Cancelled: ${cancelledCount}, Failed: ${failedCount}, Skipped (already left queue): ${skippedGoneCount}."
""",
    script_file=None,
))@
