Este es el código de Carbon que usamos para calcular tiempos. Sacamos el tiempo entre dos fechas y le sumamos una tolerancia, pero el total no la incluye:

```php
$p = $inicio->diffAsCarbonInterval($fin); // 2 minutos
$p->addSeconds(10);
$p->totalSeconds; // da 120, esperaba 130
```

Si el intervalo se crea directamente, sin partir de dos fechas, el total sí cambia. Encuentra la causa y corrígela.
