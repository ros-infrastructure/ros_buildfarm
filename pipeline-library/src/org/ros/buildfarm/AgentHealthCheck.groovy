// Copyright 2026 Open Source Robotics Foundation, Inc.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

package org.ros.buildfarm

import com.cloudbees.groovy.cps.NonCPS
import hudson.FilePath
import hudson.model.Action
import hudson.model.Cause.UpstreamCause
import hudson.model.CauseAction
import hudson.model.Computer
import hudson.model.Node
import hudson.model.ParametersAction
import hudson.node_monitors.AbstractDiskSpaceMonitor
import hudson.node_monitors.DiskSpaceMonitor
import hudson.node_monitors.DiskSpaceMonitorDescriptor.DiskSpace
import hudson.node_monitors.Messages
import hudson.node_monitors.NodeMonitor
import hudson.slaves.OfflineCause.UserCause
import java.util.logging.Logger
import jenkins.model.Jenkins

/**
 * Trusted-library agent preflight health checks ported from Freestyle System Groovy builders:
 * - builder_system-groovy_check-free-disk-space.xml.em
 * - builder_check-docker.xml.em
 *
 * All non-Serializable Jenkins model access is confined to @NonCPS methods so Pipeline CPS
 * checkpoints remain cleanly serializable across controller restarts.
 */
class AgentHealthCheck implements Serializable {
  private static final long serialVersionUID = 1L

  @NonCPS
  static Map checkFreeDiskSpace(String nodeName, def rawBuild) {
    List<String> logs = ['# BEGIN SECTION: Check free disk space']
    try {
      Node node = resolveNode(nodeName)
      if (node == null) {
        logs.add("WARNING: Could not resolve Jenkins node '${nodeName}'; skipping DiskSpaceMonitor check")
        return [ok: true, reason: '', logs: logs]
      }
      FilePath rootPath = node.getRootPath()
      if (rootPath == null) {
        logs.add("WARNING: Jenkins node '${nodeName}' has no rootPath; skipping DiskSpaceMonitor check")
        return [ok: true, reason: '', logs: logs]
      }

      long usableDiskSpace = rootPath.getUsableDiskSpace()
      logs.add("Usable disk space = ${usableDiskSpace} bytes")

      def monitors = NodeMonitor.getAll()
      for (int i = 0; i < monitors.size(); i++) {
        def monitor = monitors[i]
        if (!(monitor instanceof DiskSpaceMonitor)) {
          continue
        }
        long freeSpaceThreshold = monitor.getThresholdBytes()
        logs.add("Free space threshold = ${freeSpaceThreshold} bytes")

        if (usableDiskSpace < freeSpaceThreshold) {
          String reason = 'Free disk space is lower than the threshold, aborting this build, disabling the agent, rescheduling the job'
          logs.add(reason)
          Computer computer = node.toComputer()
          if (computer != null) {
            DiskSpace diskSpace = new DiskSpace(rootPath.getRemote(), usableDiskSpace)
            diskSpace.setThreshold(freeSpaceThreshold)
            diskSpace.setTotalSize(rootPath.getTotalDiskSpace())
            diskSpace.setTrigger(monitor.getClass())
            computer.setTemporarilyOffline(true, diskSpace)
            Logger logger = Logger.getLogger(AbstractDiskSpaceMonitor.class.getName())
            logger.warning(Messages.DiskSpaceMonitor_MarkedOffline(computer.getName()))
          }
          rescheduleWithSameParameters(rawBuild)
          return [ok: false, reason: reason, logs: logs]
        }
        break
      }
      return [ok: true, reason: '', logs: logs]
    } finally {
      logs.add('# END SECTION')
    }
  }

  @NonCPS
  static Map handleDockerFailure(String nodeName, def rawBuild, int exitCode) {
    String reason = "'docker run' failed (exit code ${exitCode})"
    List<String> logs = [
      reason,
      'Marking agent temporarily offline and rescheduling build with the same parameters',
    ]
    Node node = resolveNode(nodeName)
    Computer computer = node != null ? node.toComputer() : null
    if (computer != null) {
      computer.setTemporarilyOffline(true, new UserCause(null, "'docker run' failed"))
    }
    rescheduleWithSameParameters(rawBuild)
    return [ok: false, reason: reason, logs: logs]
  }

  @NonCPS
  private static Node resolveNode(String nodeName) {
    Jenkins jenkins = Jenkins.get()
    if (!nodeName || nodeName == 'master' || nodeName == 'built-in') {
      return jenkins
    }
    return jenkins.getNode(nodeName)
  }

  @NonCPS
  private static void rescheduleWithSameParameters(def rawBuild) {
    if (rawBuild == null) {
      return
    }
    def job = rawBuild.getParent()
    List<Action> actions = [new CauseAction(new UpstreamCause(rawBuild))]
    def paramActions = rawBuild.getActions(ParametersAction)
    if (paramActions != null) {
      for (int i = 0; i < paramActions.size(); i++) {
        actions.add(paramActions[i])
      }
    }
    job.scheduleBuild2(1, actions as Action[])
  }
}
