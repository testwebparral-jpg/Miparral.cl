# Configuración de Supabase

1. Crea un proyecto Supabase y ejecuta `migrations/20261221090000_initial_schema.sql` desde SQL Editor.
2. Copia `.env.example` como `.env.local` y configura la URL del proyecto y la clave pública `anon`/publishable. Nunca pongas la `service_role` en el navegador.
3. En Authentication, habilita Google y agrega las URL de desarrollo y producción a los redirect URLs.
4. Asigna el rol de administrador manualmente desde SQL Editor, usando el correo del usuario ya registrado:

   ```sql
   insert into public.user_roles (user_id, role)
   select id, 'admin'::public.app_role
   from auth.users
   where email = 'admin@tu-dominio.cl'
   on conflict do nothing;
   ```

5. Habilita Maps JavaScript API en Google Cloud, configura facturación y restringe la clave de navegador por HTTP referrer y API. Guarda esa clave en `VITE_GOOGLE_MAPS_API_KEY`.
6. Ejecuta `npm install` y `npm run dev`.

La migración inicia el punto global del mapa en Parral con las coordenadas indicadas. El panel del administrador permite mover el pin y guardar otro punto global; las selecciones del catálogo no cambian ese punto. Los pagos deben confirmarse desde una función servidor/webhook de Mercado Pago, nunca desde el navegador.
