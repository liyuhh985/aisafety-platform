package com.safety.pojo.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class SendCodeDTO {
    @NotBlank(message = "邮箱不能为空")
    @Email(message = "邮箱格式不正确")
    private String email;

    @NotBlank(message = "请先完成安全验证")
    @Size(max = 64, message = "安全验证标识不合法")
    @Pattern(
            regexp = "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
            message = "安全验证标识不合法")
    private String captchaId;

    @NotBlank(message = "请输入安全验证码")
    @Pattern(regexp = "^[A-Za-z0-9]{4,8}$", message = "安全验证码不合法")
    private String captchaCode;
}
