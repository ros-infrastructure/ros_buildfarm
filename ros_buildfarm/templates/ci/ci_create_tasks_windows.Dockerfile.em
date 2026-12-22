# escape=`
# generated from @template_name

@# the instructions up to 'pixi list' are the same as for the devel jobs, so
@# that Docker can reuse the layers
@(TEMPLATE(
    'snippet/from_base_image.Dockerfile.em',
    base_image='mcr.microsoft.com/windows/server:%s' % os_code_name,
))@

# automatic invalidation once every day
RUN echo "@today_str"

# Pixi needs the Visual C++ runtime
RUN powershell -NoProfile -Command "irm https://aka.ms/vs/17/release/vc_redist.x64.exe -OutFile vc_redist.x64.exe"
RUN vc_redist.x64.exe /install /quiet /norestart

@(TEMPLATE('snippet/install_pixi_windows.Dockerfile.em'))@

RUN pixi init --channel conda-forge --platform win-64 C:\pixi_ws
WORKDIR C:\pixi_ws

@# TODO: the Python version is per ROS distro (REP 2000), this is Rolling's
RUN pixi add python=3.14 git empy pyyaml
@# rosdep needs to be 0.27.0 or newer for the conda installer
RUN pixi add --pypi catkin_pkg rosdep rosdistro rospkg
RUN pixi --color never --no-progress -q list

@[for repos_file in repos_file_names]@
COPY @repos_file C:\@repos_file
@[end for]@

ENV PYTHONPATH=C:\ros_buildfarm
@{
args = \
    ' ' + (rosdistro_name or '""') + \
    ' ' + os_name + \
    ' ' + os_code_name + \
    ' ' + arch + \
    ' --workspace-root ' + ' '.join(workspace_mount_point) + \
    ' --env-vars ' + ' '.join(['%s=%s' % key_value for key_value in env_vars.items()])
cmds = [
    'pixi run python -u' + \
    ' C:\\ros_buildfarm\\scripts\\ci\\create_workspace_task_generator.py' + \
    args + \
    ' --dockerfile-dir C:\\docker_create_workspace' + \
    ' --build-tool ' + build_tool + \
    ' --ros-version ' + str(ros_version) + \
    ' --install-packages ' + ' '.join(install_packages) + \
    ' --repos-file-urls ' + ' '.join('file:///C:/%s' % repos_file for repos_file in repos_file_names) + \
    ' --repository-names ' + ' '.join(repository_names) + \
    ((' --package-names ' + ' '.join(package_names)) if package_names else '') + \
    (' --package-dependencies' if package_dependencies else '') + \
    ' --custom-rosdep-urls ' + ' '.join(custom_rosdep_urls) + \
    ' --test-branch "%s"' % (test_branch or '') + \
    ' --skip-rosdep-keys ' + ' '.join(skip_rosdep_keys) + \
    ' --package-selection-args ' + ' '.join(package_selection_args),
    'pixi run python -u' + \
    ' C:\\ros_buildfarm\\scripts\\ci\\build_task_generator.py' + \
    args + \
    ' --testing' + \
    ' --dockerfile-dir C:\\docker_build_and_test' + \
    ' --build-tool ' + build_tool + \
    ' --ros-version ' + str(ros_version) + \
    ' --build-tool-args ' + ' '.join(
        a if ' ' not in a else '"%s"' % a for a in build_tool_args or []) + \
    ' --build-tool-test-args ' + ' '.join(
        a if ' ' not in a else '"%s"' % a for a in build_tool_test_args or []),
]
}@
# Shell form so that cmd.exe runs it
CMD "@(' && '.join(cmds))"
