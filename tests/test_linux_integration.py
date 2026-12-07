"""Integración del AppImage en el escritorio de Linux (se prueba sin Linux)."""

from anotador.core.linux_integration import (DESKTOP_FILE, desktop_entry, desktop_file_path,
                                             exec_argument, icon_path, install,
                                             installed_command, is_installed, uninstall)


def _env(tmp_path):
    return {"HOME": str(tmp_path / "ana")}


def test_paths_follow_xdg(tmp_path):
    env = _env(tmp_path)
    share = tmp_path / "ana" / ".local" / "share"
    assert desktop_file_path(env) == share / "applications" / "anotop-at.desktop"
    assert icon_path(env) == share / "icons" / "hicolor" / "256x256" / "apps" / "anotop-at.png"
    custom = tmp_path / "datos"
    assert desktop_file_path({"XDG_DATA_HOME": str(custom)}).parent == custom / "applications"
    # Una ruta relativa no vale según el estándar: se usa la de siempre.
    assert desktop_file_path(dict(env, XDG_DATA_HOME="relativa")) == desktop_file_path(env)


def test_exec_argument_quotes_and_escapes():
    assert exec_argument("/home/ana/Apps/Anotop.at.AppImage") == '"/home/ana/Apps/Anotop.at.AppImage"'
    assert exec_argument("/home/ana/Mis Apps/a.AppImage") == '"/home/ana/Mis Apps/a.AppImage"'
    # Comillas: \" · dólar: \$ · y cada \ se dobla otra vez para el archivo.
    assert exec_argument('/x/"$100%"/a') == r'"/x/\\"\\$100%%\\"/a"'


def test_desktop_entry_opens_pdfs():
    entry = desktop_entry("/home/ana/Anotop.at.AppImage")
    lines = entry.splitlines()
    assert lines[0] == "[Desktop Entry]"
    assert 'Exec="/home/ana/Anotop.at.AppImage" %F' in lines
    assert "MimeType=application/pdf;" in lines
    assert "Icon=anotop-at" in lines


def test_install_and_uninstall(tmp_path):
    env, commands = _env(tmp_path), []
    appimage = "/home/ana/Apps/Anotop.at.AppImage"
    assert not is_installed(appimage, env)
    install(appimage, b"PNG", env, run=lambda command, **kw: commands.append(command))
    assert icon_path(env).read_bytes() == b"PNG"
    assert is_installed(appimage, env)
    assert not is_installed("/otra/carpeta/Anotop.at.AppImage", env)  # se movió el archivo
    assert ["xdg-mime", "default", DESKTOP_FILE, "application/pdf"] in commands

    uninstall(env, run=lambda command, **kw: commands.append(command))
    assert not desktop_file_path(env).exists() and not icon_path(env).exists()
    assert installed_command(env) is None


def test_missing_system_tools_are_not_an_error(tmp_path):
    def run(command, **kw):
        raise FileNotFoundError(command[0])
    install("/a.AppImage", b"PNG", _env(tmp_path), run=run)
    assert is_installed("/a.AppImage", _env(tmp_path))


def test_dialog_adds_and_removes_the_app(qapp, tmp_path):
    from anotador.ui.linux_dialog import LinuxIntegrationDialog

    env = _env(tmp_path)
    dialog = LinuxIntegrationDialog(appimage="/home/ana/Anotop.at.AppImage", environ=env,
                                    run=lambda command, **kw: None)
    assert "aún no" in dialog.status.text()
    assert not dialog.uninstall_button.isEnabled()
    dialog.install_button.click()
    assert dialog.status.text().startswith("✓")
    assert icon_path(env).read_bytes().startswith(b"\x89PNG")
    dialog.uninstall_button.click()
    assert not desktop_file_path(env).exists()


def test_dialog_from_source_code_is_disabled(qapp, tmp_path, monkeypatch):
    from anotador.ui.linux_dialog import LinuxIntegrationDialog

    monkeypatch.delenv("APPIMAGE", raising=False)
    dialog = LinuxIntegrationDialog(environ=_env(tmp_path))
    assert not dialog.install_button.isEnabled()
