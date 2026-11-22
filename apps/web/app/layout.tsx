import "./globals.css";
import React from "react";

export const metadata = {
  title: "VisiProof AI — Dashboard",
  description: "Automated Synthetic Visual Reasoning Benchmark & Multimodal Model Evaluation Engine for Manufacturing Quality Inspection",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Archivo:wght@600;700&family=PT+Sans:wght@400;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap"
          rel="stylesheet"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block"
          rel="stylesheet"
        />
        <style>{`
          .material-symbols-outlined, .material-symbols-rounded, .material-symbols-sharp, .material-icons {
            display: inline-block;
            width: 1em;
            height: 1em;
            line-height: 1 !important;
            box-sizing: content-box;
            overflow: hidden;
            white-space: nowrap;
            direction: ltr;
            vertical-align: middle;
          }
        `}</style>
      </head>
      <body className="bg-sidebar-bg text-light-on-background font-body antialiased">
        {children}
      </body>
    </html>
  );
}
