<?php
// EXPECT: 1
// error_log(print_r(...)) of a sensitive class instance.
function dump(): void
{
    $card = new CreditCard('4111111111111111');
    error_log(print_r($card, true));
}
