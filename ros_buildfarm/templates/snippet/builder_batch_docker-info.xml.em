@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'echo # BEGIN SECTION: cpu info',
        'echo %PROCESSOR_IDENTIFIER%',
        'echo %NUMBER_OF_PROCESSORS% logical processors',
        'echo # END SECTION',
        'echo # BEGIN SECTION: Windows version',
        'ver',
        'echo # END SECTION',
        'echo # BEGIN SECTION: docker version',
        'docker version || exit /b 1',
        'echo # END SECTION',
        'echo # BEGIN SECTION: docker info',
        'docker info || exit /b 1',
        'echo # END SECTION',
    ]),
))@
