"""Finding the gateway's control socket in an agent home, with the contract's checks."""

import hashlib
import os
import socket

import pytest

from budha.hermes import rendezvous


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "hermes"
    path.mkdir(mode=0o700)
    return path


@pytest.fixture
def listeners():
    opened = []

    def listen(path, mode=0o600):
        server = socket.socket(socket.AF_UNIX)
        server.bind(str(path))
        os.chmod(path, mode)
        opened.append(server)
        return path

    yield listen
    for server in opened:
        server.close()


def write_pointer(home, target, mode=0o600):
    pointer = home / "gateway.sock.path"
    pointer.write_text(str(target))
    os.chmod(pointer, mode)


def pointer_target_dir(tmp_path, home):
    digest = hashlib.sha256(str(home.resolve()).encode()).hexdigest()[:16]
    directory = tmp_path / "run" / f"hermes-gw-{digest}"
    directory.mkdir(parents=True, mode=0o700)
    return directory


def test_no_socket_means_no_gateway(home):
    assert rendezvous.find_socket(home) is None


def test_a_private_socket_in_the_home_is_used(home, listeners):
    sock = listeners(home / "gateway.sock")

    assert rendezvous.find_socket(home) == sock


def test_a_home_others_can_write_is_refused(home, listeners):
    listeners(home / "gateway.sock")
    os.chmod(home, 0o770)

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)


def test_a_socket_others_can_reach_is_refused_without_a_pointer(home, listeners):
    listeners(home / "gateway.sock", mode=0o666)

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)


def test_the_pointer_is_followed_when_there_is_no_direct_socket(tmp_path, home, listeners):
    target = listeners(pointer_target_dir(tmp_path, home) / "control.sock")
    write_pointer(home, target)

    assert rendezvous.find_socket(home) == target


def test_the_pointer_replaces_a_socket_on_a_mount_that_ignores_chmod(tmp_path, home, listeners):
    listeners(home / "gateway.sock", mode=0o666)
    target = listeners(pointer_target_dir(tmp_path, home) / "control.sock")
    write_pointer(home, target)

    assert rendezvous.find_socket(home) == target


def test_a_pointer_to_another_homes_directory_is_refused(tmp_path, home, listeners):
    directory = tmp_path / "run" / "hermes-gw-0000000000000000"
    directory.mkdir(parents=True, mode=0o700)
    write_pointer(home, listeners(directory / "control.sock"))

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)


def test_a_pointer_others_can_read_is_refused(tmp_path, home, listeners):
    target = listeners(pointer_target_dir(tmp_path, home) / "control.sock")
    write_pointer(home, target, mode=0o644)

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)


def test_a_pointer_that_is_a_symlink_is_refused(tmp_path, home, listeners):
    target = listeners(pointer_target_dir(tmp_path, home) / "control.sock")
    real = tmp_path / "real-pointer"
    real.write_text(str(target))
    os.chmod(real, 0o600)
    (home / "gateway.sock.path").symlink_to(real)

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)


def test_a_target_directory_others_can_enter_is_refused(tmp_path, home, listeners):
    directory = pointer_target_dir(tmp_path, home)
    target = listeners(directory / "control.sock")
    os.chmod(directory, 0o755)
    write_pointer(home, target)

    with pytest.raises(rendezvous.UnsafeSocket):
        rendezvous.find_socket(home)
