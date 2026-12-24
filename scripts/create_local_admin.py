import getpass

from server import create_local_admin
from scripts.init_local_db import initialize_database


def main():
    initialize_database()
    email = input("Correo del administrador: ").strip()
    full_name = input("Nombre (opcional): ").strip() or "Administrador"
    password = getpass.getpass("Contraseña (de 6 a 8 caracteres): ")
    confirmation = getpass.getpass("Confirma la contraseña: ")
    if password != confirmation:
        raise SystemExit("Las contraseñas no coinciden.")

    user_id = create_local_admin(email, password, full_name)
    print("Administrador local creado/actualizado: {}".format(email))
    print("ID: {}".format(user_id))


if __name__ == "__main__":
    main()
