class BasePlatform:
    def is_authenticated(self) -> bool:
        raise NotImplementedError

    def login(self) -> None:
        raise NotImplementedError

    def logout(self) -> None:
        raise NotImplementedError

    def get_games(self) -> list[dict]:
        """Tüm oyunları (hesaptaki) liste olarak döner. [{'app_name': '...', 'title': '...'}, ...]"""
        raise NotImplementedError

    def install_game(self, app_name: str, install_path: str, title: str = ""):
        """Ownde olan bir oyunu belirtilen yola kurar."""
        raise NotImplementedError

    def uninstall_game(self, app_name: str):
        """Uygulamayı platform sisteminden siler."""
        raise NotImplementedError

    def get_installed_games(self) -> list[dict]:
        """Sisteme bu platform tarafından kurulmuş oyunları döner."""
        raise NotImplementedError

    def verify_game(self, app_name: str):
        """Oyunun dosya bütünlüğünü doğrular ve eksik/bozuk dosyaları onarır."""
        raise NotImplementedError
