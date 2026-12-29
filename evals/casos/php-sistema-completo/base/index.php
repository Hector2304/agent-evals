<?php
require 'recursos/html.php';
?>
<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><title>Entrar</title></head>
<body>
<form method="post" action="modulos/Control_Acceso.php">
<input name="correo" type="email" required>
<input name="clave" type="password" required>
<button>Entrar</button>
</form>
<?php if (isset($_GET['error'])) { echo '<p>Datos incorrectos.</p>'; } ?>
</body>
</html>
