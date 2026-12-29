<?php
require '../clases/Taller.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Taller())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Taller.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Nombre <input name="nombre" value="<?php echo $d ? e($d['nombre']) : ''; ?>"></label>
<label>Cupo <input name="cupo" value="<?php echo $d ? e($d['cupo']) : ''; ?>"></label>
<label>Instructor <input name="instructor_id" value="<?php echo $d ? e($d['instructor_id']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
