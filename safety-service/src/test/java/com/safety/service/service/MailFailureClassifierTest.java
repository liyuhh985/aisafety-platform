package com.safety.service.service;

import jakarta.mail.SendFailedException;
import org.junit.jupiter.api.Test;
import org.springframework.mail.MailAuthenticationException;
import org.springframework.mail.MailSendException;

import java.net.ConnectException;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MailFailureClassifierTest {

    @Test
    void authenticationConnectionAndUnknownMailFailuresAreInfrastructureFailures() {
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailAuthenticationException("auth failed")));
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("network down", new ConnectException("refused"))));
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("unclassified mail failure")));
    }

    @Test
    void explicitInvalidRecipientDoesNotTripGlobalCircuit() {
        assertFalse(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("recipient rejected",
                        new SendFailedException("invalid recipient"))));
    }
}
