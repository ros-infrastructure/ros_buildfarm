[workspace]
name = "ros_buildfarm"
channels = ["conda-forge"]
platforms = ["@platform"]

[dependencies]
@[for name, spec in sorted(dependencies.items())]@
"@name" = "@spec"
@[end for]@

[feature.test.dependencies]
@[for name, spec in sorted(test_dependencies.items())]@
"@name" = "@spec"
@[end for]@

[environments]
test = ["test"]
