import Link from "next/link";

import { ErrorScreen } from "@/components/shared/error-screen";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <ErrorScreen
      code="404"
      title="No encontramos esa página"
      description="La dirección no existe o fue movida. Revise el enlace o vuelva al inicio."
      actions={
        <Button asChild>
          <Link href="/">Ir al inicio</Link>
        </Button>
      }
    />
  );
}
