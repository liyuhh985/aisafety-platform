package com.safety.service.service;

import org.junit.jupiter.api.Test;
import org.springframework.mail.MailAuthenticationException;
import org.springframework.mail.MailSendException;

import java.net.ConnectException;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MailFailureClassifierTest {

    @Test
    void authenticationAndConnectionFailuresAreInfrastructureFailures() {
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailAuthenticationException("auth failed")));
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("network down", new ConnectException("refused"))));
    }

    @Test
    void unknownRecipientLevelFailureDoesNotTripGlobalCircuit() {
        assertFalse(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("recipient rejected")));
    }
}
