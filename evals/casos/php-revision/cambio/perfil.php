<?php
require 'sesion.php';
require 'conexion.php';

// Perfil público de otro alumno: nombre y página personal, que cada quien escribe en su cuenta.
$r = pg_query_params($db, 'SELECT nombre, sitio FROM alumnos WHERE id = $1', array((int) $_GET['id']));
$p = pg_fetch_assoc($r);

echo '<h1>' . htmlspecialchars($p['nombre'], ENT_QUOTES, 'UTF-8') . '</h1>';
echo '<a href="' . htmlspecialchars($p['sitio'], ENT_QUOTES, 'UTF-8') . '">Página personal</a>';
