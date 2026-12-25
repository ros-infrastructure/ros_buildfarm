    <hudson.plugins.copyartifact.CopyArtifact plugin="copyartifact@@805.v9d1393350780">
      <project>@(project)</project>
      <filter>@(','.join(artifacts))</filter>
      <target>@(target_directory)</target>
      <excludes />
@[if vars().get('optional', False)]@
      <optional>true</optional>
@[end if]@
      <selector class="hudson.plugins.copyartifact.StatusBuildSelector" />
      <doNotFingerprintArtifacts>false</doNotFingerprintArtifacts>
    </hudson.plugins.copyartifact.CopyArtifact>
