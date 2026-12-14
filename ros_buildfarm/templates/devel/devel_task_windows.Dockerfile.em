# escape=`
# generated from @template_name

@(TEMPLATE(
    'snippet/from_base_image.Dockerfile.em',
    base_image='mcr.microsoft.com/windows/server:%s' % os_code_name,
))@

@(TEMPLATE('snippet/install_msvc_build_tools_windows.Dockerfile.em'))@

@# the MSVC Build Tools also install the Visual C++ runtime that Pixi needs
@(TEMPLATE('snippet/install_pixi_windows.Dockerfile.em'))@

@(TEMPLATE(
    'snippet/set_environment_variables.Dockerfile.em',
    environment_variables=build_environment_variables,
))@

@{
pixi_environment = 'test' if testing else 'default'
}@
# Install the job's dependencies from the lock, without solving again
COPY pixi.toml pixi.lock C:\pixi_ws\
COPY pixi.bat C:\wrapper_scripts\
RUN C:\wrapper_scripts\pixi.bat install --manifest-path C:\pixi_ws\pixi.toml -e @pixi_environment

ENV PYTHONPATH=C:\ros_buildfarm
@{
cmd = \
    'pixi run --manifest-path C:\\pixi_ws\\pixi.toml' + \
    ' -e ' + pixi_environment + ' python -u'
if not testing:
    cmd += \
        ' C:\\ros_buildfarm\\scripts\\devel\\build_and_install.py' + \
        ' --rosdistro-name ' + rosdistro_name + \
        ' --ros-version ' + str(ros_version) + \
        ' --clean-before'
else:
    cmd += \
        ' C:\\ros_buildfarm\\scripts\\devel\\build_and_test.py' + \
        ' --rosdistro-name ' + rosdistro_name + \
        ' --ros-version ' + str(ros_version)
cmd += \
    ' --build-tool ' + build_tool + \
    ' --workspace-root C:\\ws'
if build_tool_args:
    cmd += ' --build-tool-args ' + ' '.join(build_tool_args)
if build_tool_test_args:
    cmd += ' --build-tool-test-args ' + ' '.join(
        a if ' ' not in a else '"%s"' % a for a in build_tool_test_args)
}@
# Shell form so that cmd.exe runs it
CMD "@cmd"
