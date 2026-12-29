<?php
require __DIR__ . '/../lib/acceso.php';
require __DIR__ . '/../lib/Torneos.php';
?>
<h1>Mis torneos</h1>
<ul>
<?php foreach (Torneos::todos() as $t) { ?>
    <li><?= htmlspecialchars($t['nombre']) ?> <a href="exportar.php?torneo=<?= $t['id'] ?>">Resultados en Excel</a></li>
<?php } ?>
</ul>
