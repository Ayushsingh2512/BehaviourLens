import "./style.css";
export const metadata = {
  title: "BehaviourLens · Model observability",
  description: "Measure and investigate behavioral drift",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
