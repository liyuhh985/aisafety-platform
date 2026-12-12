package com.safety.service.service;

import jakarta.mail.SendFailedException;
import jakarta.mail.internet.AddressException;
import org.springframework.mail.MailAuthenticationException;
import org.springframework.mail.MailException;
import org.springframework.mail.MailSendException;

import java.net.ConnectException;
import java.net.SocketException;
import java.net.UnknownHostException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Locale;
import java.util.Set;

final class MailFailureClassifier {

    private MailFailureClassifier() {}

    static boolean isInfrastructureFailure(Throwable throwable) {
        return isInfrastructureFailure(
                throwable,
                Collections.newSetFromMap(new IdentityHashMap<>()));
    }

    private static boolean isInfrastructureFailure(Throwable throwable, Set<Throwable> seen) {
        if (throwable == null || !seen.add(throwable)) {
            return false;
        }
        if (throwable instanceof MailAuthenticationException
                || throwable instanceof ConnectException
                || throwable instanceof SocketException
                || throwable instanceof UnknownHostException) {
            return true;
        }
        String className = throwable.getClass().getName();
        if (className.endsWith(".MailConnectException")
                || className.endsWith(".MailServerException")) {
            return true;
        }
        if (className.endsWith(".SMTPSendFailedException")) {
            return isTemporarySmtpFailure(throwable);
        }
        if (throwable instanceof SendFailedException || throwable instanceof AddressException) {
            return false;
        }

        if (throwable instanceof MailSendException mailSendException) {
            boolean sawNestedFailure = false;
            Exception[] nested = mailSendException.getMessageExceptions();
            if (nested != null) {
                for (Exception exception : nested) {
                    sawNestedFailure = true;
                    if (isInfrastructureFailure(exception, seen)) {
                        return true;
                    }
                }
            }
            if (sawNestedFailure) {
                return false;
            }
        }

        Throwable cause = throwable.getCause();
        if (cause != null) {
            if (isInfrastructureFailure(cause, seen)) {
                return true;
            }
            if (cause instanceof SendFailedException || cause instanceof AddressException) {
                return false;
            }
        }
        return throwable instanceof MailException;
    }

    private static boolean isTemporarySmtpFailure(Throwable throwable) {
        Integer returnCode = readInteger(throwable, "getReturnCode");
        if (returnCode != null && returnCode >= 400 && returnCode < 500) {
            return true;
        }
        String command = readString(throwable, "getCommand");
        if (command == null) {
            return false;
        }
        String normalized = command.trim().toUpperCase(Locale.ROOT);
        return normalized.startsWith("AUTH")
                || normalized.startsWith("EHLO")
                || normalized.startsWith("HELO")
                || normalized.startsWith("MAIL FROM");
    }

    private static Integer readInteger(Throwable throwable, String methodName) {
        try {
            Object value = throwable.getClass().getMethod(methodName).invoke(throwable);
            return value instanceof Number number ? number.intValue() : null;
        } catch (ReflectiveOperationException e) {
            return null;
        }
    }

    private static String readString(Throwable throwable, String methodName) {
        try {
            Object value = throwable.getClass().getMethod(methodName).invoke(throwable);
            return value instanceof String string ? string : null;
        } catch (ReflectiveOperationException e) {
            return null;
        }
    }
}
