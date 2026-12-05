<?php
// EXPECT: 0
// A harmless entry of $_SERVER.
function access($logger): void
{
    $logger->info('uri ' . $_SERVER['REQUEST_URI']);
}
