{
  description = "Uni.Sem9.NetworkAdministration devShell";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      devShells = forAllSystems (pkgs:
        let
          ansibleUnwrappedPython = pkgs.python3.override {
            packageOverrides = final: prev: {
              ansible-core = prev.ansible-core.overridePythonAttrs {
                dontWrapPythonPrograms = true;
              };
              molecule = prev.molecule.overridePythonAttrs {
                dontWrapPythonPrograms = true;
              };
            };
          };

          ansiblePython = ansibleUnwrappedPython.withPackages (ps: [
            ps.ansible-core
            ps.molecule
            ps.docker
            ps.requests
          ]);
        in
        {
          default = pkgs.mkShell {
            name = "uni-sem9-network-admin";
            packages = with pkgs; [
              (opentofu.withPlugins (p: [
                p.dmacvicar_libvirt
                p.hashicorp_local
                p.hashicorp_tls
              ]))
              ansiblePython
              ansible-lint
              yamllint
              uv
              python314
              go-jsonnet
              ruff
              jq
              gnumake
              curl
              cdrkit
            ];

            shellHook = ''
              export UV_PYTHON="${pkgs.python314}/bin/python3"
              export UV_PYTHON_DOWNLOADS=never
              export MOLECULE_LOCAL_PYTHON="${ansiblePython}/bin/python3"
            '';
          };
        });
    };
}
