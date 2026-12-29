<?php
require '../clases/Asistencia.php';
require '../recursos/acceso.php';
exigir_rol(array('admin', 'instructor'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = array('id' => 0, 'taller_id' => '', 'persona_id' => '', 'fecha' => '');
?>
<form method="post" action="../modulos/Control_Asistencia.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Taller <input name="taller_id" value="<?php echo $d ? e($d['taller_id']) : ''; ?>"></label>
<label>Persona <input name="persona_id" value="<?php echo $d ? e($d['persona_id']) : ''; ?>"></label>
<label>Fecha <input name="fecha" value="<?php echo $d ? e($d['fecha']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
