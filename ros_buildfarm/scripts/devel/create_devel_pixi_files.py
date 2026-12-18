# Copyright 2026 Open Source Robotics Foundation, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import argparse
import os
import subprocess
import sys

from ros_buildfarm.argument import add_argument_build_tool
from ros_buildfarm.argument import add_argument_env_vars
from ros_buildfarm.argument import add_argument_pixi_dir
from ros_buildfarm.argument import add_argument_require_gpu_support
from ros_buildfarm.argument import add_argument_ros_version
from ros_buildfarm.argument import add_argument_run_abichecker
from ros_buildfarm.common import conda_platform_mapping
from ros_buildfarm.common import get_generic_build_dependencies
from ros_buildfarm.common import get_generic_test_dependencies
from ros_buildfarm.common import get_packages_in_workspaces
from ros_buildfarm.scripts.devel.create_devel_task_generator import \
    get_build_and_recursive_run_dependencies
from ros_buildfarm.scripts.devel.create_devel_task_generator import \
    get_dependencies
from ros_buildfarm.scripts.devel.create_devel_task_generator import \
    get_run_and_test_dependencies
from ros_buildfarm.scripts.devel.create_devel_task_generator import \
    initialize_resolver
from ros_buildfarm.scripts.devel.create_devel_task_generator import \
    resolve_names
from ros_buildfarm.templates import expand_template

# Without these pins the solver picks a Python and a colcon-core
# that don't work for Rolling.
# TODO: these versions should come from the ROS distro
PINNED_CONDA_DEPENDENCIES = {
    'colcon-core': '>=0.21.1',
    'python': '3.14.*',
}


def main(argv=sys.argv[1:]):
    parser = argparse.ArgumentParser(
        description="Generate the 'pixi.toml' and 'pixi.lock' files "
                    'for the devel job of a conda target')
    parser.add_argument(
        '--rosdistro-name',
        required=True,
        help='The name of the ROS distro to identify the setup file to be '
             'sourced')
    parser.add_argument(
        '--workspace-root',
        nargs='+',
        help='The root path of the workspace to compile')
    parser.add_argument(
        '--os-name',
        required=True,
        help="The OS name (e.g. 'windows')")
    parser.add_argument(
        '--os-code-name',
        required=True,
        help="The OS code name (e.g. 'ltsc2025')")
    parser.add_argument(
        '--arch',
        required=True,
        help="The architecture (e.g. 'amd64')")
    add_argument_build_tool(parser, required=True)
    add_argument_ros_version(parser)
    add_argument_env_vars(parser)
    add_argument_run_abichecker(parser)
    add_argument_require_gpu_support(parser)
    add_argument_pixi_dir(parser, required=True)
    args = parser.parse_args(argv)

    if args.build_tool != 'colcon':
        raise RuntimeError(
            "Conda targets only support the build tool 'colcon'")
    if len(args.workspace_root) > 1:
        raise RuntimeError('Conda targets only support one workspace root')
    if args.run_abichecker:
        raise RuntimeError('Conda targets do not support --run-abichecker')
    if args.require_gpu_support:
        raise RuntimeError(
            'Conda targets do not support --require-gpu-support')
    try:
        platform = conda_platform_mapping[(args.os_name, args.arch)]
    except KeyError:
        raise RuntimeError(
            "No conda platform for '%s' on '%s'" % (args.os_name, args.arch))

    condition_context = dict(args.env_vars)
    condition_context['ROS_DISTRO'] = args.rosdistro_name
    condition_context['ROS_VERSION'] = args.ros_version

    pkgs = get_packages_in_workspaces(args.workspace_root, condition_context)
    print('Found the following packages:')
    for pkg_name in sorted(pkg.name for pkg in pkgs.values()):
        print('  -', pkg_name)

    context = initialize_resolver(
        args.rosdistro_name, args.os_name, args.os_code_name)

    build_depends = get_dependencies(
        pkgs.values(), 'build', get_build_and_recursive_run_dependencies)
    build_names = get_generic_build_dependencies(
        args.os_name, args.build_tool)
    build_names += sorted(resolve_names(build_depends, **context))

    run_and_test_depends = get_dependencies(
        pkgs.values(), 'run and test', get_run_and_test_dependencies)
    test_names = get_generic_test_dependencies(
        args.os_name, args.build_tool)
    test_names += sorted(resolve_names(run_and_test_depends, **context))

    content = get_pixi_toml_content(platform, build_names, test_names)
    os.makedirs(args.pixi_dir, exist_ok=True)
    pixi_toml = os.path.join(args.pixi_dir, 'pixi.toml')
    print("Generating '%s':" % pixi_toml)
    for line in content.splitlines():
        print(' ', line)
    with open(pixi_toml, 'w') as h:
        h.write(content)

    subprocess.check_call(['pixi', 'lock', '--manifest-path', pixi_toml])


def get_pixi_toml_content(platform, build_names, test_names):
    dependencies = {name: '*' for name in build_names}
    dependencies.update(PINNED_CONDA_DEPENDENCIES)
    test_dependencies = {
        name: '*' for name in test_names if name not in dependencies}
    return expand_template('snippet/pixi.toml.em', {
        'platform': platform,
        'dependencies': dependencies,
        'test_dependencies': test_dependencies,
    })


if __name__ == '__main__':
    sys.exit(main())
