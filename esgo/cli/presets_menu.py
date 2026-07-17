from esgo.core.presets_manager import PresetsManager
from esgo.core.i18n import _t

def menu_manage_presets():
    pm = PresetsManager()
    while True:
        presets = pm.get_all()
        print(f"\n=== {_t('presets_title')} ===")
        if not presets:
            print(_t('presets_empty'))
        else:
            for idx, (name, data) in enumerate(presets.items(), 1):
                print(f"{idx}) {name}")
                if data.get('env_vars'): print(f"   [{_t('presets_env')}]: {data['env_vars']}")
                if data.get('winetricks'): print(f"   [Winetricks]: {data['winetricks']}")
                if data.get('arguments'): print(f"   [{_t('presets_args')}]: {data['arguments']}")
                
        print(f"\n1) {_t('presets_create')}")
        print(f"2) {_t('presets_delete')}")
        print(f"q) {_t('menu_back')}")
        
        choice = input(f"\n{_t('choice')}: ").strip().lower()
        if choice == '1':
            p_name = input(f"\n{_t('presets_name_prompt')}: ").strip()
            if not p_name: continue
            
            print(f"\n{_t('presets_blank_hint')}")
            e_vars = input(f"{_t('presets_env_prompt')}: ").strip()
            w_tricks = input(f"{_t('presets_winetricks_prompt')}: ").strip()
            args = input(f"{_t('presets_args_prompt')}: ").strip()
            
            pm.add_preset(p_name, e_vars, w_tricks, args)
            print(f"\n[{_t('info')}] {_t('presets_created').format(name=p_name)}")
        elif choice == '2':
            if not presets: continue
            del_name = input(f"{_t('presets_delete_prompt')}: ").strip()
            if pm.delete_preset(del_name):
                print(_t('presets_deleted').format(name=del_name))
            else:
                print(_t('presets_not_found'))
        elif choice == 'q':
            break
        else:
            print(_t('error_invalid_choice'))
