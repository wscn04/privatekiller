<?php
// EXPECT: 0
// all() on something that is not a request.
function report($logger, $orders): void
{
    $logger->info('orders', $orders->all());
}
