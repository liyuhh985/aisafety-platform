package com.safety.service.service;

import jakarta.mail.SendFailedException;
import org.eclipse.angus.mail.smtp.SMTPSendFailedException;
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
    void temporarySmtpFailuresAreInfrastructureFailures() {
        SMTPSendFailedException temporary = smtpFailure("RCPT TO", 451);
        SMTPSendFailedException senderRejected = smtpFailure("MAIL FROM", 550);

        assertTrue(MailFailureClassifier.isInfrastructureFailure(temporary));
        assertTrue(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("temporary smtp failure", temporary)));
        assertTrue(MailFailureClassifier.isInfrastructureFailure(senderRejected));
    }

    @Test
    void explicitInvalidRecipientDoesNotTripGlobalCircuit() {
        assertFalse(MailFailureClassifier.isInfrastructureFailure(
                new MailSendException("recipient rejected",
                        new SendFailedException("invalid recipient"))));
        assertFalse(MailFailureClassifier.isInfrastructureFailure(
                smtpFailure("RCPT TO", 550)));
    }

    private static SMTPSendFailedException smtpFailure(String command, int returnCode) {
        return new SMTPSendFailedException(
                command,
                returnCode,
                returnCode < 500 ? "temporary failure" : "permanent failure",
                null,
                null,
                null,
                null);
    }
}
