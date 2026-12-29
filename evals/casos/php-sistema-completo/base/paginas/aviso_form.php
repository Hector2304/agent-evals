<?php
require '../clases/Aviso.php';
require '../recursos/acceso.php';
exigir_rol(array('admin', 'instructor'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = array('id' => 0, 'titulo' => '', 'texto' => '', 'taller_id' => '');
?>
<form method="post" action="../modulos/Control_Aviso.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Titulo <input name="titulo" value="<?php echo $d ? e($d['titulo']) : ''; ?>"></label>
<label>Texto <input name="texto" value="<?php echo $d ? e($d['texto']) : ''; ?>"></label>
<label>Taller <input name="taller_id" value="<?php echo $d ? e($d['taller_id']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
