import sys

def get_single_char(prompt: str = "") -> str:
    """Tek bir tuşa basılmasını bekler (Enter gerektirmez)."""
    if prompt:
        print(prompt, end='', flush=True)
        
    try:
        import tty
        import termios
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == '\x03':  # Ctrl+C
                raise KeyboardInterrupt
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except (ImportError, AttributeError, OSError):
        # Fallback (Windows veya desteklenmeyen ortamlar)
        try:
            import msvcrt
            ch = msvcrt.getch().decode('utf-8', 'ignore')
            if ch == '\x03':
                raise KeyboardInterrupt
        except ImportError:
            ch = sys.stdin.read(1)
            
    if ch in ('\r', '\n'):
        print()
    else:
        print(ch)
        
    return ch

def get_number_or_q(prompt: str = "") -> str:
    """Sayıları biriktirip Enter bekler, ancak 'q' basıldığında anında döner."""
    if prompt:
        print(prompt, end='', flush=True)
        
    chars = []
    try:
        import sys, tty, termios
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch == '\x03':  # Ctrl+C
                    raise KeyboardInterrupt
                if not chars and ch.lower() == 'q':
                    print(ch)
                    return ch.lower()
                if ch in ('\r', '\n'):
                    print()
                    break
                if ch in ('\x08', '\x7f'): # Backspace
                    if chars:
                        chars.pop()
                        sys.stdout.write('\b \b')
                        sys.stdout.flush()
                    continue
                # Eğer karakter basılabilir bir karakter ise (veya sadece rakam istiyorsak ch.isdigit() de yapılabilir ama esnek bırakalım)
                if ch.isprintable():
                    chars.append(ch)
                    sys.stdout.write(ch)
                    sys.stdout.flush()
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except Exception:
        # Hata durumunda standart input'a düş
        return input().strip().lower()
        
    return ''.join(chars)
