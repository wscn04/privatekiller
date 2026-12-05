<?php
// EXPECT: 0
function run($logger) { $value = 'ok'; $fn = function() { $value = $password; }; $logger->info($value); }
