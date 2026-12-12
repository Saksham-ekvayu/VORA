/* eslint-disable react/prop-types */

import { useState } from "react";

import { Link, useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { useAuth } from "@/context/authContext/useAuth";
import { toast } from "sonner";
import {
  formatMfaErrorMessage,
  loginApi,
  verifyLoginMfaApi,
} from "@/services/authService";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import PageTitle from "@/components/custom/PageTitle";
import Icon from "@/components/custom/icon/Icon";
import TwoFactorChallengeCard from "./components/TwoFactorChallengeCard";
import { validateLoginForm } from "@/utils/formValidation";

function Login() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [formData, setFormData] = useState({ email: "", password: "" });
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [twoFactorChallenge, setTwoFactorChallenge] = useState(null);

  const completeLoginSession = (response) => {
    const loggedInUser = response.data.user;
    login(loggedInUser, response.data.token, response.data.tenantId);
    toast.dismiss();
    toast.success(response.message || "Login successful");

    if (loggedInUser?.needsPasswordChange) {
      void navigate(ROUTES.auth.changePassword);
      return;
    }

    void navigate(ROUTES.inbox);
  };

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isLoading) return;
    const errors = validateLoginForm(formData);
    if (Object.keys(errors).length) {
      toast.error(Object.values(errors)[0]);
      return;
    }
    setIsLoading(true);

    try {
      const response = await loginApi(formData.email, formData.password);
      if (response.data?.requiresTwoFactor) {
        setTwoFactorChallenge({
          challengeToken: response.data.challengeToken,
          email: response.data.user?.email || formData.email,
        });
        return;
      }
      completeLoginSession(response);
    } catch (error) {
      console.error(
        "Login error:",
        error.message || "Invalid email or password"
      );
      toast.dismiss();
      toast.error(error.message || "Invalid email or password");
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyTwoFactor = async ({ useRecoveryCode, code }) => {
    if (!twoFactorChallenge?.challengeToken || isLoading) return;
    if (!code || (!useRecoveryCode && code.length !== 6)) {
      toast.error(
        useRecoveryCode
          ? "Please enter a valid recovery code"
          : "Please enter the 6-digit authenticator code"
      );
      return;
    }

    setIsLoading(true);
    try {
      const response = await verifyLoginMfaApi({
        challengeToken: twoFactorChallenge.challengeToken,
        ...(useRecoveryCode ? { recoveryCode: code } : { code }),
      });
      completeLoginSession(response);
    } catch (error) {
      toast.dismiss();
      toast.error(
        formatMfaErrorMessage(error, "Two-factor verification failed")
      );
      if (error?.status === 401) {
        setTwoFactorChallenge(null);
      }
    } finally {
      setIsLoading(false);
    }
  };

  if (twoFactorChallenge) {
    return (
      <TwoFactorChallengeCard
        email={twoFactorChallenge.email}
        isLoading={isLoading}
        onBack={() => setTwoFactorChallenge(null)}
        onVerify={handleVerifyTwoFactor}
      />
    );
  }

  return (
    <div className="w-full max-w-md rounded border border-border bg-card p-8 shadow-lg animate-in fade-in duration-500">
      <PageTitle title="Login" />
      {/* Title */}
      <h1
        className="
            text-4xl
            font-bold
            bg-primary
            bg-clip-text text-transparent
            tracking-[-1px]
            leading-[1.2]
            mb-2
          "
      >
        Welcome Back
      </h1>

      <p className="text-muted-foreground mb-6">
        Sign in to your account to continue
      </p>

      {/* Form */}
      <form className="space-y-4" onSubmit={handleSubmit}>
        {/* Email */}
        <div className="space-y-2">
          <Label htmlFor="email">Email address</Label>
          <Input
            id="email"
            type="email"
            name="email"
            leftIcon="mail"
            value={formData.email}
            onChange={handleChange}
            required
            placeholder="Enter your email"
            className="w-full mt-1"
          />
        </div>

        {/* Password */}
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <div className="relative mt-1">
            <Input
              id="password"
              type={showPassword ? "text" : "password"}
              name="password"
              leftIcon="lock"
              value={formData.password}
              onChange={handleChange}
              required
              placeholder="Enter your password"
              className="w-full pr-10"
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon name={showPassword ? "eye-off" : "eye"} size="16px" />
            </Button>
          </div>
        </div>

        {/* Button */}
        <Button
          size="lg"
          type="submit"
          disabled={isLoading}
          className="mt-2 w-full cursor-pointer"
        >
          {isLoading ? "Signing in..." : "LOGIN"}
        </Button>
      </form>

      {/* Footer */}
      <div className="mt-6 text-center text-sm">
        <Link
          to={ROUTES.auth.forgotPassword}
          className="font-medium text-primary hover:underline"
        >
          Forgot password?
        </Link>
      </div>
    </div>
  );
}

export default Login;
