<?php
require '../recursos/acceso.php';
exigir_sesion();
require '../recursos/encabezado.php';
?>
<ul>
<li><a href="taller_lista.php">Talleres</a></li>
<li><a href="horario_lista.php">Horarios</a></li>
<li><a href="aviso_lista.php">Avisos</a></li>
</ul>
<?php require '../recursos/pie.php';
