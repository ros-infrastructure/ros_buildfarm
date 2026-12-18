# escape=`
# generated from @template_name

@# the instructions up to 'pixi list' are the same as for the CI task
@# generation and the devel jobs, so that Docker can reuse the layers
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

# to import the repositories and select the packages
RUN pixi add vcstool colcon-core colcon-metadata colcon-package-information colcon-package-selection colcon-recursive-crawl colcon-ros
# needed for 'vcs custom --git --args merge' invocation
RUN pixi run git config --global user.email "jenkins@@ros.invalid" && pixi run git config --global user.name "Jenkins ROS"

@(TEMPLATE(
    'snippet/set_environment_variables.Dockerfile.em',
    environment_variables=build_environment_variables,
))@

# always invalidate to actually have the latest rosdep state
RUN echo "@now_str"

@(TEMPLATE(
    'snippet/rosdep_init_pixi.Dockerfile.em',
    custom_rosdep_urls=custom_rosdep_urls,
))@

@[for repos_file in repos_file_names]@
COPY @repos_file C:\@repos_file
@[end for]@

ENV PYTHONPATH=C:\ros_buildfarm
@{
cmds = [
    'pixi run rosdep update',

    'pixi run python -u' + \
    ' C:\\ros_buildfarm\\scripts\\ci\\create_workspace.py' + \
    ' ' + (rosdistro_name or '""') + \
    ' --workspace-root ' + workspace_root[-1] + \
    ' --repos-file-urls ' + ' '.join('file:///C:/%s' % repos_file for repos_file in repos_file_names) + \
    ' --repository-names ' + ' '.join(repository_names) + \
    ((' --package-names ' + ' '.join(package_names)) if package_names else '') + \
    (' --package-dependencies' if package_dependencies else '') + \
    ' --test-branch "%s"' % (test_branch or ''),

    'pixi run python -u' + \
    ' C:\\ros_buildfarm\\scripts\\ci\\create_ci_pixi_files.py' + \
    ' ' + (rosdistro_name or '""') + \
    ' ' + os_name + \
    ' ' + os_code_name + \
    ' ' + arch + \
    ' --workspace-root ' + workspace_root[-1] + \
    ' --pixi-dir C:\\docker_build_and_test' + \
    ' --build-tool ' + build_tool + \
    ' --ros-version ' + str(ros_version) + \
    ' --env-vars ' + ' '.join(build_environment_variables) + \
    ' --install-packages ' + ' '.join(install_packages or []) + \
    ' --skip-rosdep-keys ' + ' '.join(skip_rosdep_keys or []) + \
    ' --package-selection-args ' + ' '.join(package_selection_args or []),
]
}@
# Shell form so that cmd.exe runs it
CMD "@(' && '.join(cmds))"
