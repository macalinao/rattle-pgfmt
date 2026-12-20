{
  description = "Proof-checked PostgreSQL formatter written in Rattle";

  inputs = {
    nixpkgs.url = "https://api.flakehub.com/f/pinned/DeterminateSystems/nixpkgs-weekly/0.1.1137158%2Brev-f13cc2263db2091fb4650f8029eb334455cbde33/01a2857a-5761-7d72-8b8e-f185afef7869/source.tar.gz";
    rattle-src = {
      url = "github:anthropics/rattle/3237c1496bb7566637d2bacf51c67d8c984d4e56";
      flake = false;
    };
  };

  outputs = { self, nixpkgs, rattle-src }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      compiler = pkgs.fetchurl {
        url = "https://github.com/CS21B043/rattle-bench/releases/download/rattle-3237c1496/rattle-3237c1496-x86_64-linux.tar.zst";
        sha256 = "05c736b843a8db2713e532f3c047bb35ba4d3f7d05e24341dc5c36dc4b74af8d";
      };
      notices = pkgs.fetchurl {
        url = "https://github.com/CS21B043/rattle-bench/releases/download/rattle-3237c1496/rattle-3237c1496-notices.tar.gz";
        sha256 = "640d16d45a5b627183488a1c1b7ce12e89033c65ff67dfbace024b8e282227be";
      };
      toolchain = pkgs.runCommand "rattle-toolchain-3237c1496" {
        nativeBuildInputs = [ pkgs.zstd ];
      } ''
        mkdir -p "$out/bin" "$out/share/rattle" "$out/share/licenses/rattle"
        tar --zstd -xf ${compiler} --strip-components=1 -C "$out/bin"
        echo 'f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0  rattle' \
          | (cd "$out/bin" && sha256sum -c)
        cp -R ${rattle-src}/. "$out/share/rattle/"
        chmod u+w "$out/share/rattle/rattle"
        mkdir -p "$out/share/rattle/rattle/build"
        ln -s "$out/bin/rattle" "$out/share/rattle/rattle/build/rattle"
        tar -xf ${notices} -C "$out/share/licenses/rattle"
      '';
      lowerPriorityBazel = pkgs.writeShellScriptBin "bazel" ''
        exec ${pkgs.coreutils}/bin/nice -n 19 ${pkgs.util-linux}/bin/ionice -c3 ${pkgs.bazel_9}/bin/bazel "$@"
      '';
      bazel = lowerPriorityBazel // { inherit (pkgs.bazel_9) version override; };
      # Bazel resolves module metadata even when dependency archives are vendored.
      # Reconstruct its offline registry from the committed lock's content hashes.
      registryFiles = (builtins.fromJSON (builtins.readFile ./MODULE.bazel.lock)).registryFileHashes;
      registry = pkgs.runCommand "rattle-pgfmt-bazel-registry" { } (
        "mkdir -p \"$out\"\n"
        + pkgs.lib.concatStringsSep "\n" (pkgs.lib.mapAttrsToList (url: sha256:
          let
            file = pkgs.fetchurl { inherit url sha256; };
            path = pkgs.lib.removePrefix "https://bcr.bazel.build/" url;
          in ''install -Dm644 ${file} "$out"/${pkgs.lib.escapeShellArg path}''
        ) (pkgs.lib.filterAttrs (url: hash:
          pkgs.lib.hasPrefix "https://bcr.bazel.build/" url && builtins.isString hash
        ) registryFiles))
      );
      # AnTT's local repository rule is reconstructed by Bazel offline.
      crates = (builtins.fromTOML (builtins.readFile (rattle-src + "/antt/Cargo.lock"))).package;
      anttDist = pkgs.runCommand "rattle-antt-crate-dist" { } (
        "mkdir -p \"$out\"\n"
        + pkgs.lib.concatMapStringsSep "\n" (crate:
          let
            name = "${crate.name}-${crate.version}.crate";
            archive = pkgs.fetchurl {
              inherit name;
              url = "https://static.crates.io/crates/${crate.name}/${name}";
              sha256 = crate.checksum;
            };
          in ''ln -s ${archive} "$out"/${name}''
        ) (builtins.filter (crate: crate ? checksum) crates)
      );
      actionPath = pkgs.lib.makeBinPath (
        with pkgs; [ bash coreutils findutils gawk gnugrep gnused ]
      );
      actionShell = pkgs.writeShellScript "rattle-bazel-action-shell" ''
        export PATH="${actionPath}:$PATH"
        exec ${pkgs.bash}/bin/bash "$@"
      '';
      pgfmt = pkgs.buildBazelPackage {
        pname = "rattle-pgfmt";
        version = "0.1.0";
        src = self;
        inherit bazel;
        bazelTargets = [ "//:pgfmt" ];
        bazelBuildFlags = [ "--spawn_strategy=local" ];
        bazelFlags = [
          "--shell_executable=${pkgs.bash}/bin/bash"
          "--repo_env=PATH"
          "--action_env=PATH"
        ];
        nativeBuildInputs = [ pkgs.git pkgs.which ];
        postPatch = ''
          substituteInPlace MODULE.bazel --replace-fail \
            '../../anthropics/rattle/rattle' '${toolchain}/share/rattle/rattle'
          substituteInPlace .bazelversion --replace-fail '9.3.1' '${pkgs.bazel_9.version}'
        '';
        fetchAttrs = {
          hash = "sha256-Jd9uPOcElLHK9ocIgLr0tWgDdoonDr80CmaX0wjqy3w=";
          postInstall = ''
            mv "$out" "$TMPDIR/bazel-deps.tar"
            ${pkgs.gzip}/bin/gzip -n -c "$TMPDIR/bazel-deps.tar" > "$out"
          '';
        };
        buildAttrs.bazelBuildFlags = [
          "--spawn_strategy=local"
          "--registry=file://${registry}"
          "--distdir=${anttDist}"
          "--shell_executable=${actionShell}"
          "--action_env=PATH=${actionPath}"
          "--lockfile_mode=off"
        ];
        buildAttrs.installPhase = ''
          runHook preInstall
          install -Dm755 bazel-bin/pgfmt "$out/bin/pgfmt"
          runHook postInstall
        '';
        meta.mainProgram = "pgfmt";
        meta.platforms = [ system ];
      };
    in {
      packages.${system} = { default = pgfmt; inherit pgfmt toolchain; };
      apps.${system}.default = { type = "app"; program = "${pgfmt}/bin/pgfmt"; };
      devShells.${system}.default = pkgs.mkShell {
        packages = [
          pkgs.bazelisk pkgs.bazel_9 toolchain pkgs.pgformatter
          (pkgs.python3.withPackages (python: [ python.pglast ]))
        ];
        RATTLE_WORKSPACE = "${toolchain}/share/rattle/rattle";
        USE_BAZEL_VERSION = pkgs.bazel_9.version;
      };
    };
}
