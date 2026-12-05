FROM archlinux:base
RUN pacman --noconfirm -Syu && \
    pacman --noconfirm -S --needed archiso base-devel git sudo curl && \
    useradd -m build && \
    echo 'build ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/build && \
    chmod 440 /etc/sudoers.d/build && \
    rm -rf /var/cache/pacman/pkg/*
WORKDIR /workdir
