{
  description = "os-ml: measuring the cost of OS abstraction for ML inference";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  inputs.crux.url = "github:ShaharyarShakir/crux/v0.2.4";
  inputs.crux.inputs.nixpkgs.follows = "nixpkgs";

  outputs = {
    nixpkgs,
    crux,
    ...
  }: let
    system = "x86_64-linux";
    pkgs = nixpkgs.legacyPackages.${system};

    # Startup files for the interactive zsh: load the user's own configuration,
    # then keep the Nix tools first on PATH so it cannot replace them.
    zshConfig = pkgs.symlinkJoin {
      name = "os-ml-zsh-config";
      paths = [
        (pkgs.writeTextDir ".zshenv" ''
          [[ -f $HOME/.zshenv ]] && source $HOME/.zshenv
        '')
        (pkgs.writeTextDir ".zshrc" ''
          ZDOTDIR=$HOME
          [[ -f $HOME/.zshrc ]] && source $HOME/.zshrc

          _os_ml_path() {
            typeset -gU path
            path=(''${(s.:.)OS_ML_PATH} $path)
          }
          _os_ml_path
          # Again before each prompt, after hooks such as direnv have run.
          precmd_functions+=(_os_ml_path)
        '')
      ];
    };
  in {
    devShells.${system}.default = pkgs.mkShell {
      name = "os-ml";

      # Stop the Nix compiler wrapper adding hardening flags we did not ask for.
      hardeningDisable = ["all"];

      packages = with pkgs; [
        crux.packages.${system}.default
        cmake
        ninja
        gdb
        qemu_kvm
        python313
        uv
        zsh
        # Static C library, bootloader and image tools for the two guests.
        glibc.static
        limine
        xorriso
        cpio
      ];

      LIMINE_DIR = "${pkgs.limine}/share/limine";
      # The Linux guest: Nix's stock kernel and a statically linked busybox.
      GUEST_KERNEL = "${pkgs.linuxPackages.kernel}/bzImage";
      GUEST_BUSYBOX = "${pkgs.pkgsStatic.busybox}/bin/busybox";

      # uv uses the Python from Nix instead of downloading one.
      UV_PYTHON = "${pkgs.python313}/bin/python3.13";
      UV_PYTHON_DOWNLOADS = "never";

      # PyPI wheels (torch, numpy) expect these libraries.
      LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [pkgs.stdenv.cc.cc.lib pkgs.zlib];

      # Keep flags from the calling shell out of the builds.
      shellHook = ''
        unset CFLAGS CXXFLAGS LDFLAGS

        # Interactive "nix develop" continues in zsh. "nix develop -c" does not.
        if [[ $- == *i* ]]; then
          export OS_ML_PATH="$PATH"
          ZDOTDIR=${zshConfig} exec ${pkgs.zsh}/bin/zsh
        fi
      '';
    };
  };
}
