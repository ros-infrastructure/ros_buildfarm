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

# one solve for both environments, so shared packages get the same versions
[environments]
default = { solve-group = "devel" }
test = { features = ["test"], solve-group = "devel" }
