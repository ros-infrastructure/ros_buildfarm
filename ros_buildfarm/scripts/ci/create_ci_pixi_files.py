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
from pathlib import Path
import subprocess
import sys

from ros_buildfarm.argument import add_argument_arch
from ros_buildfarm.argument import add_argument_build_tool
from ros_buildfarm.argument import add_argument_env_vars
from ros_buildfarm.argument import add_argument_install_packages
from ros_buildfarm.argument import add_argument_os_code_name
from ros_buildfarm.argument import add_argument_os_name
from ros_buildfarm.argument import add_argument_package_selection_args
from ros_buildfarm.argument import add_argument_pixi_dir
from ros_buildfarm.argument import add_argument_ros_version
from ros_buildfarm.argument import add_argument_rosdistro_name
from ros_buildfarm.argument import add_argument_skip_rosdep_keys
from ros_buildfarm.colcon import locate_packages
from ros_buildfarm.common import conda_platform_mapping
from ros_buildfarm.common import get_generic_build_dependencies
from ros_buildfarm.common import get_generic_test_dependencies
from ros_buildfarm.common import get_packages_in_workspaces
from ros_buildfarm.common import Scope
from ros_buildfarm.scripts.devel.create_devel_pixi_files import \
    get_pixi_toml_content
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


def main(argv=sys.argv[1:]):
    parser = argparse.ArgumentParser(
        description="Generate the 'pixi.toml' and 'pixi.lock' files for the "
                    'packages selected in a CI workspace of a conda target')

    # Positional
    add_argument_rosdistro_name(parser)
    add_argument_os_name(parser)
    add_argument_os_code_name(parser)
    add_argument_arch(parser)

    add_argument_build_tool(parser, required=True)
    add_argument_env_vars(parser)
    add_argument_install_packages(parser)
    add_argument_package_selection_args(parser)
    add_argument_pixi_dir(parser, required=True)
    add_argument_ros_version(parser)
    add_argument_skip_rosdep_keys(parser)
    parser.add_argument(
        '--workspace-root', required=True,
        help='The root path of the workspace')
    args = parser.parse_args(argv)

    if args.build_tool != 'colcon':
        raise RuntimeError(
            "Conda targets only support the build tool 'colcon'")
    platform = conda_platform_mapping[(args.os_name, args.arch)]
    source_space = os.path.join(args.workspace_root, 'src')

    with Scope('SUBSECTION', 'mark packages with IGNORE files'):
        all_packages = locate_packages(source_space)
        selected_packages = all_packages
        if args.package_selection_args:
            print(
                'Using package selection arguments:',
                args.package_selection_args)
            selected_packages = locate_packages(
                source_space, extra_args=args.package_selection_args)

            to_ignore = all_packages.keys() - selected_packages.keys()
            print('Ignoring %d packages' % len(to_ignore))
            for package in sorted(to_ignore):
                print('-', package)
                Path(all_packages[package], 'COLCON_IGNORE').touch()

        print('There are %d packages which meet selection criteria' %
              len(selected_packages))

    with Scope('SUBSECTION', 'resolve the dependencies'):
        condition_context = dict(args.env_vars)
        condition_context['ROS_DISTRO'] = args.rosdistro_name
        condition_context['ROS_VERSION'] = args.ros_version
        pkgs = get_packages_in_workspaces(
            [args.workspace_root], condition_context)

        # neither the skipped keys nor the ignored packages are resolved
        not_resolved = set(args.skip_rosdep_keys or []) | all_packages.keys()
        build_depends = get_dependencies(
            pkgs.values(), 'build', get_build_and_recursive_run_dependencies)
        run_and_test_depends = get_dependencies(
            pkgs.values(), 'run and test', get_run_and_test_dependencies)

        context = initialize_resolver(
            args.rosdistro_name, args.os_name, args.os_code_name)
        build_names = \
            get_generic_build_dependencies(args.os_name, args.build_tool) + \
            (args.install_packages or []) + \
            sorted(resolve_names(build_depends - not_resolved, **context))
        test_names = \
            get_generic_test_dependencies(args.os_name, args.build_tool) + \
            sorted(resolve_names(
                run_and_test_depends - not_resolved, **context))

    content = get_pixi_toml_content(platform, build_names, test_names)
    os.makedirs(args.pixi_dir, exist_ok=True)
    pixi_toml = os.path.join(args.pixi_dir, 'pixi.toml')
    print("Generating '%s':" % pixi_toml)
    for line in content.splitlines():
        print(' ', line)
    with open(pixi_toml, 'w') as h:
        h.write(content)

    subprocess.check_call(['pixi', 'lock', '--manifest-path', pixi_toml])


if __name__ == '__main__':
    sys.exit(main())
